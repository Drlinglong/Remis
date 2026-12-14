import {
  fileExtension, flatFilePath, isPreviewFile, normalizePreviewPath, parseRelativePath, PREVIEW_ROOTS, previewPrefix,
} from './paths.js'

const MISSING = new Set(['NotFoundError', 'TypeMismatchError'])

async function optionalHandle(read) {
  try {
    return await read()
  } catch (error) {
    if (MISSING.has(error.name)) return null
    throw error
  }
}

async function getSubdirectory(parent, name, caseFallback = true) {
  const exact = await optionalHandle(() => parent.getDirectoryHandle(name))
  if (exact || !caseFallback) return exact
  const key = name.toLowerCase()
  for await (const [physicalName, handle] of parent.entries()) {
    if (handle.kind === 'directory' && physicalName.toLowerCase() === key) return handle
  }
  return null
}

async function locate(root, names) {
  let directory = root
  const physicalNames = []
  for (const name of names) {
    directory = await getSubdirectory(directory, name)
    if (!directory) return null
    physicalNames.push(directory.name)
  }
  return { directory, names: physicalNames }
}

async function chooseRoot(handle) {
  const key = handle.name.toLowerCase()
  if (key === 'game' || key === 'gui') return handle
  // Only a direct game/ child may be the installation's root. Prefer any
  // preview resources next to that child when the selected folder has both.
  const game = await getSubdirectory(handle, 'game', key === 'victoria 3')
  if (!game) return handle
  for (const name of PREVIEW_ROOTS) {
    if (await getSubdirectory(handle, name, false)) return handle
  }
  return await getSubdirectory(game, 'gui') ? game : handle
}

async function* enumerate(directory, initialPath) {
  const pending = [{ directory, parts: initialPath }]
  while (pending.length) {
    const { directory: current, parts } = pending.pop()
    for await (const [name, entry] of current.entries()) {
      const next = [...parts, name]
      const path = next.join('/')
      const checked = parseRelativePath(path)
      if (!checked || checked.length !== next.length) continue
      if (entry.kind === 'directory') pending.push({ directory: entry, parts: next })
      else if (entry.kind === 'file' && isPreviewFile(next)) yield path
    }
  }
}

export async function directorySource(handle) {
  if (!handle || handle.kind !== 'directory') throw new TypeError('Select a directory to read Victoria 3 files.')
  const root = await chooseRoot(handle)
  const guiOnly = root.name.toLowerCase() === 'gui'

  async function openDirectory(parts) {
    if (guiOnly && parts[0] !== 'gui') return null
    const found = await locate(root, guiOnly ? parts.slice(1) : parts)
    if (!found) return null
    const physical = guiOnly ? found.names : found.names.slice(1)
    return { directory: found.directory, parts: [parts[0], ...physical] }
  }

  return {
    name: handle.name,
    async list(prefix, extension) {
      const parts = previewPrefix(prefix, extension)
      if (!parts) return []
      const location = await openDirectory(parts)
      if (!location) return []
      const paths = []
      const requested = extension?.toLowerCase()
      for await (const path of enumerate(location.directory, location.parts)) {
        if (!requested || fileExtension(path) === requested) paths.push(path)
      }
      return paths
    },
    async readFile(path) {
      const parts = normalizePreviewPath(path)
      if (!parts || !isPreviewFile(parts)) return null
      const name = parts.pop()
      const location = await openDirectory(parts)
      if (!location) return null
      const { directory } = location
      const exact = await optionalHandle(() => directory.getFileHandle(name))
      if (exact) return optionalHandle(() => exact.getFile())
      // A FileSystemDirectoryHandle can use a case-sensitive filesystem even
      // though engine references and Workshop paths often vary in case.
      for await (const [physicalName, file] of directory.entries()) {
        if (file.kind === 'file' && physicalName.toLowerCase() === name.toLowerCase()) {
          return optionalHandle(() => file.getFile())
        }
      }
      return null
    },
  }
}

function mountFolder(paths) {
  const location = paths[0][0].toLowerCase()
  if (location === 'gui') return 0
  if (location === 'game') return 1
  const ownResources = paths.some(parts => parts.length >= 3 && PREVIEW_ROOTS.includes(parts[1].toLowerCase()))
  const installedGame = paths.some(parts => parts.length >= 4
    && parts[1].toLowerCase() === 'game' && parts[2].toLowerCase() === 'gui')
  return !ownResources && installedGame ? 2 : 1
}

export function fileSource(files) {
  const pathToFile = new Map()
  const folded = new Map()
  const folders = new Map()

  function add(file, parts) {
    if (!parts) return
    const normalized = normalizePreviewPath(parts.join('/'))
    if (!normalized || !isPreviewFile(normalized)) return
    const path = normalized.join('/')
    if (!pathToFile.has(path)) pathToFile.set(path, file)
    if (!folded.has(path.toLowerCase())) folded.set(path.toLowerCase(), file)
  }

  for (const file of files || []) {
    if (!file?.webkitRelativePath) {
      add(file, flatFilePath(file?.name))
      continue
    }
    const parts = parseRelativePath(file.webkitRelativePath)
    if (!parts || parts.length < 2) continue
    const folder = parts[0]
    if (!folders.has(folder)) folders.set(folder, [])
    folders.get(folder).push({ file, parts })
  }

  for (const entries of folders.values()) {
    const skip = mountFolder(entries.map(({ parts }) => parts))
    for (const { file, parts } of entries) add(file, parts.slice(skip))
  }

  const folderName = folders.size === 1 && folders.keys().next().value
  const singleFile = pathToFile.size === 1 && pathToFile.values().next().value
  return {
    name: folderName || singleFile?.name || 'Selected files',
    async list(prefix, extension) {
      const parts = previewPrefix(prefix, extension)
      if (!parts) return []
      const start = `${parts.join('/').toLowerCase()}/`
      const requested = extension?.toLowerCase()
      return [...pathToFile.keys()].filter(path => path.toLowerCase().startsWith(start) && (!requested || fileExtension(path) === requested))
    },
    async readFile(path) {
      const parts = normalizePreviewPath(path)
      if (!parts || !isPreviewFile(parts)) return null
      const normalized = parts.join('/')
      return pathToFile.get(normalized) ?? folded.get(normalized.toLowerCase()) ?? null
    },
  }
}
