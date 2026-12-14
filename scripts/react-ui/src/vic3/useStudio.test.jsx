import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, renderHook, waitFor } from '@testing-library/react';
import { useStudio } from './useStudio.js';
import { visit } from './demo.js';

function file(name, text) {
  const bytes = new TextEncoder().encode(text);
  return { name, size: bytes.length, arrayBuffer: async () => bytes.buffer };
}

describe('Vic3 preview workflow', () => {
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
      measureText: value => ({ width: value.length * 10 }),
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('previews pasted text without replacing the demo, including across language changes', async () => {
    const { result } = renderHook(() => useStudio(true));
    const description = () => result.current.scene?.boxes.find(b => b.node.name === 'description')?.node.text;
    await waitFor(() => expect(description()).toBe('英国国王乔治五世前往法国的巴黎进行访问。'));
    const draft = '[ROOT.GetCountry.GetName]来访。';
    act(() => result.current.setDraft(draft));
    expect(description()).toBe('英国来访。');
    act(() => result.current.setEnabled(false));
    expect(description()).toBe(draft);
    expect(result.current.strings.get('DELEGATION_VISIT')).toBe(visit);
    act(() => { result.current.setEnabled(true); result.current.library.update({ language: 'english' }); });
    await waitFor(() => expect(description()).toBe('Britain来访。'));
    act(() => result.current.setDraft(''));
    expect(description()).toContain('George V');
  });

  it('keeps the selected root on a translation overlay and recovers from a rejected catalog', async () => {
    const { result } = renderHook(() => useStudio(true));
    await waitFor(() => expect(result.current.scene).toBeDefined());
    const yml = file('test_l_simp_chinese.yml', 'l_simp_chinese:\n VISIT: "到访"');
    await act(async () => result.current.library.add('files', [file('bad.txt', '')]));
    expect(result.current.error).toMatch(/No .gui/);
    expect(result.current.catalog.demo).toBe(true);
    await act(async () => result.current.library.add('files', [yml]));
    expect(result.current.catalog.textOnly).toBe(true);
    expect(result.current.busy).toBeFalsy();
    expect(result.current.strings.get('VISIT')).toBe('到访');
    expect(result.current.scene).toBeUndefined();
    const gui = file('test.gui', 'window = { name = first } window = { name = second textbox = { text = VISIT } }');
    await act(async () => result.current.library.add('game', [gui]));
    expect(result.current.error).toBeFalsy();
    act(() => result.current.library.update({ root: result.current.catalog.roots[1].id }));
    await act(async () => result.current.library.add('files', [yml]));
    await waitFor(() => expect(result.current.scene?.labels[0].node.text).toBe('到访'));
    expect(result.current.entry.name).toBe('second');
  });

  it('reloads a static branch without rereading localization or persisting flags to another catalog', async () => {
    const { result } = renderHook(() => useStudio(true));
    const panel = file('cards.gui', `window = { name = panel
      textbox = { visible = "[Not(GetVariableSystem.Exists('shown'))]" raw_text = Help }
      textbox = { visible = "[GetVariableSystem.Exists('shown')]" raw_text = Details }
    }`);
    const title = () => result.current.scene?.labels[0]?.node.text;
    await act(async () => result.current.library.add('game', [panel]));
    await waitFor(() => expect(title()).toBe('Help'));
    const original = result.current.strings;
    act(() => result.current.library.update({ flags: new Map([['shown', true]]) }));
    await waitFor(() => expect(title()).toBe('Details'));
    expect(result.current.strings).toBe(original);
    const pack = [file('ui_l_simp_chinese.yml', 'l_simp_chinese:\n Details: "星座详情"')];
    await act(async () => result.current.library.add('translation', pack));
    await waitFor(() => expect(title()).toBe('星座详情'));
    await act(async () => result.current.library.remove('translation'));
    await waitFor(() => expect(title()).toBe('Details'));
    await act(async () => result.current.library.add('game', [panel]));
    await waitFor(() => expect(title()).toBe('Help'));
    expect(result.current.library.flags).toBeUndefined();
  });

  it('offers a directory input if the picker is unsupported, and respects cancel', async () => {
    const picker = vi.fn().mockRejectedValueOnce(new DOMException('Unavailable', 'SecurityError'))
      .mockRejectedValueOnce(new DOMException('Cancel', 'AbortError'));
    vi.stubGlobal('showDirectoryPicker', picker);
    const fallback = vi.fn();
    const { result } = renderHook(() => useStudio(true));
    await waitFor(() => expect(result.current.scene).toBeDefined());
    await act(() => result.current.library.add('game', null, fallback));
    await act(() => result.current.library.add('game', null, fallback));
    expect(fallback).toHaveBeenCalledOnce();
    expect(result.current.error).toBeFalsy();
  });
});
