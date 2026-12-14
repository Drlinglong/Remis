import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import PreviewFlags from './PreviewFlags.jsx';
import { inlineIcons } from './InlineIcons.jsx';
import { SampleText } from './reading/SampleText.jsx';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('preview sidebar', () => {
  it('applies only explicitly selected conditions and clears unsaved inputs', () => {
    const update = vi.fn();
    const choices = new Map([['hide_help', new Set()], ['Scope.GetValue', new Set(['1', '3'])]]);
    const defaults = new Map([['Scope.GetValue', '1']]);
    render(<PreviewFlags studio={{ scene: { choices, defaults }, library: { update } }} zh />);
    fireEvent.click(screen.getByText(/预览界面条件/));
    const hide = screen.getByLabelText('hide_help');
    const scope = screen.getByLabelText('Scope.GetValue');
    fireEvent.click(hide);
    fireEvent.change(scope, { target: { value: '=3' } });
    expect(update).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('应用条件'));
    expect(update).toHaveBeenCalledWith({ flags: new Map([['hide_help', true], ['Scope.GetValue', '3']]) });
    fireEvent.click(screen.getByText('全部还原'));
    expect(update).toHaveBeenLastCalledWith({ flags: undefined });
    expect(hide.checked).toBe(false);
    expect(scope.value).toBe('');
  });

  it('draws loaded icons without dropping unknown icons or the variable edit target', () => {
    const context = {};
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(context);
    const draw = vi.fn();
    const edit = vi.fn();
    const node = { props: { texture: 'gfx/test.dds' } };
    const icons = new Map([['card', [{ node, fontsize: 16, width: 1, height: 1 }]]]);
    const token = { text: '@card! #bold Gryphon#! @unknown!', raw: "[GetPlayer.GetCustom('card')]" };
    render(<SampleText parts={[token]} edit={edit} renderText={inlineIcons(icons, { draw })} />);
    expect(draw).toHaveBeenCalledWith(context, node, 0, 0, 32, 32);
    expect(screen.getByRole('button').textContent).toBe(' Gryphon @unknown!');
    fireEvent.click(screen.getByRole('img', { name: '@card!' }));
    expect(edit).toHaveBeenCalledWith(token);
  });
});
