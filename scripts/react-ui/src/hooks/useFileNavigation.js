import { useState, useEffect, useCallback, useRef } from 'react';
import { useSearchParams } from 'react-router';
import api from '../utils/api';
import { groupFiles as performGrouping } from '../utils/fileGrouping';
import { usePersistentState } from './usePersistentState';
import { readProofreadingSession } from './proofreadingSession';
import { normalizeArrayPayload } from '../utils/payload';

const isObjectRecord = (value) => value && typeof value === 'object' && !Array.isArray(value);
const normalizeProjects = (payload) => normalizeArrayPayload(
    payload,
    ['projects', 'items', 'data', 'results'],
).filter(isObjectRecord);
const normalizeProjectFiles = (payload) => normalizeArrayPayload(
    payload,
    ['files', 'items', 'data', 'results'],
).filter(file => isObjectRecord(file) && typeof file.file_path === 'string');

/**
 * Hook for managing project and file navigation in the Proofreading page.
 * Handles project selection, file list grouping, and URL sync.
 */
export const useFileNavigation = () => {
    const [searchParams, setSearchParams] = useSearchParams();
    const restoredSessionRef = useRef(readProofreadingSession());
    const queryTaskId = searchParams.get('taskId') || '';
    const requestedProjectId = (
        searchParams.get('projectId')
        || restoredSessionRef.current?.projectId
        || ''
    );
    const restoredTaskId = (
        restoredSessionRef.current?.projectId
        && restoredSessionRef.current.projectId === requestedProjectId
    )
        ? (restoredSessionRef.current?.originTaskId || '')
        : '';
    const originTaskId = queryTaskId || restoredTaskId;
    const withWorkflowContext = useCallback((params) => ({
        ...params,
        ...(originTaskId ? { taskId: originTaskId } : {}),
    }), [originTaskId]);

    // ==================== States ====================
    const [projects, setProjects] = useState([]);
    const [selectedProject, setSelectedProject] = useState(null);
    const [projectFilter, setProjectFilter] = usePersistentState('proofread_project_filter', '');

    const [sourceFiles, setSourceFiles] = useState([]);
    const [targetFilesMap, setTargetFilesMap] = useState({});
    const [currentSourceFile, setCurrentSourceFile] = useState(null);
    const [currentTargetFile, setCurrentTargetFile] = useState(null);
    const projectFilesRequestRef = useRef(0);

    // ==================== Actions ====================
    const fetchProjects = useCallback(async () => {
        try {
            const res = await api.get('/api/projects?status=active');
            setProjects(normalizeProjects(res.data));
        } catch (error) {
            console.error("Failed to load projects", error);
        }
    }, []);

    const groupFiles = useCallback((files, project) => {
        if (!project) return;
        const { sources, targetsMap } = performGrouping(files, project);
        setSourceFiles(sources);
        setTargetFilesMap(targetsMap);
    }, []);

    const fetchProjectFiles = useCallback(async (projectId, project) => {
        const requestId = ++projectFilesRequestRef.current;
        try {
            const res = await api.get(`/api/project/${projectId}/files`);
            if (requestId === projectFilesRequestRef.current) {
                groupFiles(normalizeProjectFiles(res.data), project);
            }
        } catch (error) {
            if (requestId === projectFilesRequestRef.current) {
                console.error("Failed to load project files", error);
            }
        }
    }, [groupFiles]);

    const selectProject = useCallback((project) => {
        projectFilesRequestRef.current += 1;
        setSourceFiles([]);
        setTargetFilesMap({});
        setCurrentSourceFile(null);
        setCurrentTargetFile(null);
        setSelectedProject(project);
    }, []);

    const handleProjectSelect = useCallback((val) => {
        const proj = projects.find(p => String(p.project_id) === String(val));
        if (proj) {
            if (proj !== selectedProject) selectProject(proj);
            setSearchParams(withWorkflowContext({ projectId: proj.project_id }));
        }
    }, [projects, selectProject, selectedProject, setSearchParams, withWorkflowContext]);

    const handleSourceFileChange = useCallback((val) => {
        const source = sourceFiles.find(s => s.file_id === val);
        if (source) {
            setCurrentSourceFile(source);
            const targets = targetFilesMap[source.file_id];
            if (targets && targets.length > 0) {
                setCurrentTargetFile(targets[0]);
                setSearchParams(withWorkflowContext({ projectId: selectedProject.project_id, fileId: targets[0].file_id }));
            } else {
                setCurrentTargetFile(null);
                setSearchParams(withWorkflowContext({ projectId: selectedProject.project_id, fileId: source.file_id }));
            }
        }
    }, [sourceFiles, targetFilesMap, selectedProject, setSearchParams, withWorkflowContext]);

    const handleTargetFileChange = useCallback((val) => {
        if (!currentSourceFile) return;
        const targets = targetFilesMap[currentSourceFile.file_id] || [];
        const target = targets.find(t => t.file_id === val);
        if (target) {
            setCurrentTargetFile(target);
            setSearchParams(withWorkflowContext({ projectId: selectedProject.project_id, fileId: target.file_id }));
        }
    }, [currentSourceFile, targetFilesMap, selectedProject, setSearchParams, withWorkflowContext]);

    // ==================== Effects ====================
    // Initialize: Fetch projects
    useEffect(() => {
        fetchProjects();
    }, [fetchProjects]);

    // URL Sync - Project
    useEffect(() => {
        const pId = searchParams.get('projectId') || restoredSessionRef.current?.projectId;
        if (pId && projects.length > 0 && String(selectedProject?.project_id) !== String(pId)) {
            const proj = projects.find(p => String(p.project_id) === String(pId));
            if (proj || selectedProject) selectProject(proj || null);
            if (proj) {
                if (!searchParams.get('projectId')) {
                    setSearchParams(withWorkflowContext({
                        projectId: proj.project_id,
                        ...(restoredSessionRef.current?.fileId ? { fileId: restoredSessionRef.current.fileId } : {}),
                    }), { replace: true });
                }
            }
        }
    }, [searchParams, projects, selectProject, selectedProject, setSearchParams, withWorkflowContext]);

    // Fetch files when project changes
    useEffect(() => {
        if (selectedProject) {
            fetchProjectFiles(selectedProject.project_id, selectedProject);
        }
    }, [selectedProject, fetchProjectFiles]);

    // URL Sync - File (Enforce URL source of truth)
    useEffect(() => {
        if (sourceFiles.length > 0 && selectedProject
            && (!requestedProjectId || String(selectedProject.project_id) === String(requestedProjectId))) {
            const urlFileId = searchParams.get('fileId');

            let resolvedSource = null;
            let resolvedTarget = null;

            if (urlFileId) {
                resolvedSource = sourceFiles.find(s => String(s.file_id) === String(urlFileId));
                if (resolvedSource) {
                    if (targetFilesMap[resolvedSource.file_id]?.length > 0) {
                        resolvedTarget = targetFilesMap[resolvedSource.file_id][0];
                    }
                } else {
                    for (const sId in targetFilesMap) {
                        const foundT = targetFilesMap[sId].find(t => String(t.file_id) === String(urlFileId));
                        if (foundT) {
                            resolvedSource = sourceFiles.find(s => String(s.file_id) === sId);
                            resolvedTarget = foundT;
                            break;
                        }
                    }
                }
            }

            if (!resolvedSource) {
                resolvedSource = sourceFiles[0];
                if (targetFilesMap[resolvedSource.file_id]?.length > 0) {
                    resolvedTarget = targetFilesMap[resolvedSource.file_id][0];
                }
            }

            if (resolvedSource) {
                const isMismatch = !currentSourceFile ||
                    String(currentSourceFile.file_id) !== String(resolvedSource.file_id) ||
                    String(currentTargetFile?.file_id) !== String(resolvedTarget?.file_id);

                if (isMismatch) {
                    setCurrentSourceFile(resolvedSource);
                    setCurrentTargetFile(resolvedTarget);

                    const targetId = resolvedTarget ? resolvedTarget.file_id : resolvedSource.file_id;
                    if (String(urlFileId) !== String(targetId)) {
                        setSearchParams(withWorkflowContext({
                            projectId: selectedProject.project_id,
                            fileId: targetId,
                        }), { replace: true });
                    }
                }
            }
        }
    }, [searchParams, sourceFiles, targetFilesMap, selectedProject, currentSourceFile, currentTargetFile, requestedProjectId, setSearchParams, withWorkflowContext]);

    return {
        projects,
        selectedProject,
        setSelectedProject,
        projectFilter,
        setProjectFilter,
        sourceFiles,
        targetFilesMap,
        currentSourceFile,
        currentTargetFile,
        setCurrentSourceFile,
        setCurrentTargetFile,
        handleProjectSelect,
        handleSourceFileChange,
        handleTargetFileChange,
        refreshProjectFiles: () => (
            selectedProject
                ? fetchProjectFiles(selectedProject.project_id, selectedProject)
                : Promise.resolve()
        ),
        searchParams,
        setSearchParams,
        originTaskId,
    };
};
