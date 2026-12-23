import React from 'react';
import { MantineProvider } from '@mantine/core';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
  getPublishingWorkspace,
  updatePublishingWorkspace,
} from '../components/steamWorkshop/description/descriptionService';
import SteamWorkshopPage from './SteamWorkshopPage';

vi.mock('../context/TutorialContextCore', () => {
  const tutorial = { setPageContext: vi.fn(), startTour: vi.fn() };
  return { useTutorial: () => tutorial, getTutorialKey: (key) => key };
});
vi.mock('../components/steamWorkshop/SteamWorkshopOverview', () => ({ default: () => null }));
vi.mock('../components/steamWorkshop/PublishingVersionHistory', () => ({ default: () => null }));
vi.mock('../services/projectService', () => ({
  default: { getActiveProjects: async () => ({ data: [] }) },
}));
vi.mock('../components/steamWorkshop/description/descriptionService', () => ({
  getPublishingWorkspace: vi.fn(),
  updatePublishingWorkspace: vi.fn(),
}));
vi.mock('../components/tools/WorkshopGenerator', () => ({
  default: ({ boundWorkshopItemId, refreshBinding }) => (
    <>
      <output aria-label="Generation item">{boundWorkshopItemId}</output>
      <button onClick={refreshBinding}>Refresh binding</button>
    </>
  ),
}));

const workspaceA = { workspace_id: 'a', name: 'Workspace A', workshop_item_id: '111' };
const workspaceB = { workspace_id: 'b', name: 'Workspace B', workshop_item_id: '222' };

function Navigation() {
  const navigate = useNavigate();
  return (
    <>
      <button onClick={() => navigate('/steam-workshop/b/description')}>Go to B</button>
      <button onClick={() => navigate(-1)}>Back</button>
    </>
  );
}

function renderPage() {
  render(
    <MantineProvider env="test">
      <MemoryRouter initialEntries={['/steam-workshop/a/description']}>
        <Navigation />
        <Routes>
          <Route path="/steam-workshop/:workspaceId/:section" element={<SteamWorkshopPage />} />
        </Routes>
      </MemoryRouter>
    </MantineProvider>,
  );
}

async function editBinding(itemId) {
  fireEvent.click(await screen.findByRole('button', { name: '编辑绑定' }));
  const item = await screen.findByRole('textbox', { name: /Steam Workshop ID/ });
  fireEvent.change(item, { target: { value: itemId } });
  fireEvent.click(screen.getByRole('button', { name: '保存' }));
}

describe('Steam Workshop workspace ownership', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    getPublishingWorkspace.mockImplementation(async (id) => id === 'a' ? workspaceA : workspaceB);
  });

  it('ignores an old workspace read and saves against the current workspace', async () => {
    const pendingA = Promise.withResolvers();
    getPublishingWorkspace.mockReturnValueOnce(pendingA.promise);
    updatePublishingWorkspace.mockResolvedValue({ ...workspaceB, workshop_item_id: '333' });
    renderPage();

    fireEvent.click(screen.getByRole('button', { name: 'Go to B' }));
    await screen.findByRole('heading', { name: 'Workspace B' });
    await act(async () => pendingA.resolve(workspaceA));
    expect(screen.queryByRole('heading', { name: 'Workspace A' })).not.toBeInTheDocument();

    await editBinding('333');
    expect(updatePublishingWorkspace).toHaveBeenCalledWith('b', expect.objectContaining({ workshop_item_id: '333' }));
    expect(await screen.findByLabelText('Generation item')).toHaveTextContent('333');

    fireEvent.click(screen.getByRole('button', { name: 'Back' }));
    await screen.findByRole('heading', { name: 'Workspace A' });
    expect(await screen.findByLabelText('Generation item')).toHaveTextContent('111');
  });

  it('ignores a binding save that completes after navigation', async () => {
    const pendingSave = Promise.withResolvers();
    updatePublishingWorkspace.mockReturnValue(pendingSave.promise);
    renderPage();
    await screen.findByRole('heading', { name: 'Workspace A' });
    await editBinding('444');
    expect(updatePublishingWorkspace).toHaveBeenCalledWith('a', expect.objectContaining({ workshop_item_id: '444' }));

    fireEvent.click(screen.getByRole('button', { name: 'Go to B' }));
    await screen.findByRole('heading', { name: 'Workspace B' });
    await act(async () => pendingSave.resolve({ ...workspaceA, workshop_item_id: '444' }));
    expect(screen.queryByRole('heading', { name: 'Workspace A' })).not.toBeInTheDocument();
    expect(await screen.findByLabelText('Generation item')).toHaveTextContent('222');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('keeps a binding save when a read started before it completed returns later', async () => {
    const pendingRead = Promise.withResolvers();
    const pendingSave = Promise.withResolvers();
    updatePublishingWorkspace.mockReturnValue(pendingSave.promise);
    renderPage();
    await screen.findByRole('heading', { name: 'Workspace A' });
    getPublishingWorkspace.mockReturnValueOnce(pendingRead.promise);

    await editBinding('333');
    fireEvent.click(await screen.findByRole('button', { name: 'Refresh binding' }));
    await act(async () => pendingSave.resolve({ ...workspaceA, workshop_item_id: '333' }));
    expect(screen.getByLabelText('Generation item')).toHaveTextContent('333');

    await act(async () => pendingRead.resolve(workspaceA));
    expect(screen.getByLabelText('Generation item')).toHaveTextContent('333');
  });
});
