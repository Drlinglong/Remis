import { describe, expect, it } from 'vitest'
import { directorySource, fileSource } from './index.js'

function imported(name, webkitRelativePath = '') {
  const file = new File(['initial text'], name)
  Object.defineProperty(file, 'webkitRelativePath', { value: webkitRelativePath })
  return file
}

function fileHandle(name) {
  return { name, kind: 'file', file: imported(name), async getFile() { return this.file } }
}

function folderHandle(name, children = [], log = []) {
  return {
    name,
    kind: 'directory',
    children,
    async getDirectoryHandle(key) {
      log.push(`directory:${name}/${key}`)
      const found = children.find(child => child.kind === 'directory' && child.name === key)
      if (!found) throw new DOMException('Missing', 'NotFoundError')
      return found
    },
    async getFileHandle(key) {
      log.push(`file:${name}/${key}`)
      const found = children.find(child => child.kind === 'file' && child.name === key)
      if (!found) throw new DOMException('Missing', 'NotFoundError')
      return found
    },
    async *entries() {
      log.push(`list:${name}`)
      for (const child of children) yield [child.name, child]
    },
  }
}

describe('Victoria 3 directory handle', () => {
  it('opens the installation root, lists requested subtrees lazily, and reads current handles', async () => {
    const log = []
    const makeFolder = (name, children) => folderHandle(name, children, log)
    const toolbar = fileHandle('Toolbar.gui')
    const newGame = makeFolder('game', [
      makeFolder('gui', [makeFolder('shared', [toolbar]), fileHandle('ignore.txt')]),
      makeFolder('gfx', [makeFolder('interface', [fileHandle('frame.dds')])]),
      makeFolder('localization', [makeFolder('simp_chinese', [fileHandle('strings_l_simp_chinese.yml')])]),
      makeFolder('unused', [fileHandle('secret.txt')]),
    ])
    const source = await directorySource(makeFolder('Victoria 3', [newGame]))

    expect(source.name).toBe('Victoria 3')
    expect(log.filter(call => call.startsWith('list:'))).toEqual([])
    expect(await source.list('gui', '.GUI')).toEqual(['gui/shared/Toolbar.gui'])
    expect(await source.list('localization/simp_chinese', '.yml')).toEqual(['localization/simp_chinese/strings_l_simp_chinese.yml'])
    expect(log).not.toContain('list:gfx')
    expect(log).not.toContain('list:unused')
    expect(await source.readFile('gui/shared/toolbar.gui')).toBe(toolbar.file)
    toolbar.file = new File(['updated text'], 'Toolbar.gui')
    expect(await source.readFile('gui/shared/Toolbar.gui')).toBe(toolbar.file)
    expect(await source.readFile('gfx/interface/frame.dds')).toMatchObject({ name: 'frame.dds' })
    expect(await source.readFile('unused/secret.txt')).toBeNull()
  })

  it('mounts game, mod, and direct GUI roots without searching nested mods', async () => {
    const guiHandle = folderHandle('GUI', [fileHandle('main.gui')])
    const mod = folderHandle('Current Mod', [guiHandle, folderHandle('events', [fileHandle('story.txt')])])
    const game = folderHandle('game', [guiHandle, folderHandle('mods', [mod])])
    const source = await directorySource(game)
    const modSource = await directorySource(mod)
    const guiSource = await directorySource(guiHandle)

    expect(await source.list('gui', '.gui')).toEqual(['gui/main.gui'])
    expect(await source.list('events', '.txt')).toEqual([])
    expect(await source.readFile('mods/Current Mod/events/story.txt')).toBeNull()
    expect(await modSource.list('events', '.txt')).toEqual(['events/story.txt'])
    expect(await guiSource.list('gui', '.gui')).toEqual(['gui/main.gui'])
    expect(await guiSource.list('events', '.txt')).toEqual([])
  })

  it('keeps revoked permission distinct from a missing file and rejects unsafe requests before traversal', async () => {
    const log = []
    const folder = folderHandle('game', [folderHandle('gui', [fileHandle('main.gui')], log)], log)
    const source = await directorySource(folder)

    const unsafe = ['../gui/main.gui', 'gui/../main.gui', 'gui/%2e%2E/main.gui', 'C:\\gui\\main.gui', '//server/gui/main.gui', 'https://x/gui/a.gui']
    for (const path of unsafe) expect(await source.readFile(path)).toBeNull()
    expect(await source.list('gfx', '.svg')).toEqual([])
    expect(await source.list('gui/sub/..', '.gui')).toEqual([])
    expect(await source.list('common', '.txt')).toEqual([])
    expect(await source.readFile('common/unrelated/file.txt')).toBeNull()
    expect(log).toEqual([])
    folder.getDirectoryHandle = async () => { throw new DOMException('Denied', 'NotAllowedError') }
    await expect(source.readFile('gui/main.gui')).rejects.toMatchObject({ name: 'NotAllowedError' })
  })
})

describe('Victoria 3 uploaded files', () => {
  it('mounts only concrete paths from directory uploads with the selected folder stripped', async () => {
    const source = fileSource([
      imported('vanilla.gui', 'Victoria 3/game/gui/sub/vanilla.gui'),
      imported('font.font', 'Victoria 3/game/fonts/font.font'),
      imported('replacement.gui', 'My Mod/gui/sub/replacement.gui'),
      imported('direct.gui', 'gui/sample/direct.gui'),
      imported('story.txt', 'game/events/story.txt'),
      imported('not_selected.gui', 'game/mods/Some Mod/gui/not_selected.gui'),
      imported('blocked.gui', 'My Mod/gui/../blocked.gui'),
      imported('forge.exe', 'My Mod/gui/forge.exe'),
    ])

    expect(await source.list('gui', '.gui')).toEqual(['gui/sub/vanilla.gui', 'gui/sub/replacement.gui', 'gui/sample/direct.gui'])
    expect(await source.list('events', '.txt')).toEqual(['events/story.txt'])
    expect(await source.readFile('fonts/font.font')).toMatchObject({ name: 'font.font' })
    expect(await source.readFile('gui\\sub\\REPLACEMENT.gui')).toMatchObject({ name: 'replacement.gui' })
    expect(await source.readFile('gui/blocked.gui')).toBeNull()
    expect(await source.readFile('gui/forge.exe')).toBeNull()
  })

  it('mounts explicitly selected GUI, locale and event files and excludes unrecognized extensions', async () => {
    const source = fileSource([
      imported('First.GUI'), imported('second.gui'), imported('titles_l_simp_chinese.yml'),
      imported('english.yml'), imported('samples.yml'), imported('story.txt'), imported('asset.dds'),
    ])

    expect(await source.list('gui', '.gui')).toEqual(['gui/First.GUI', 'gui/second.gui'])
    expect(await source.list('localization/simp_chinese', '.yml')).toEqual(['localization/simp_chinese/titles_l_simp_chinese.yml'])
    expect(await source.list('localization', '.yml')).toEqual(['localization/simp_chinese/titles_l_simp_chinese.yml', 'localization/english/english.yml', 'localization/samples.yml'])
    expect(await source.list('events', '.txt')).toEqual(['events/story.txt'])
    expect(await source.list('gfx', '.dds')).toEqual([])
  })
})
