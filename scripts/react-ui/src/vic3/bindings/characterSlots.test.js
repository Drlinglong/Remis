import { describe, expect, it } from 'vitest';
import { compileGui } from '../compiler/index.js';
import { bindGui, previewBranches } from './bindGui.js';
import { previewState } from './previewState.js';

const player = 'GetPlayer.MakeScope';
const variable = name => `${player}.Var('${name}')`;
const character = name => `${player}.GetVariable('${name}').GetCharacter`;
const portrait = `icon = { portrait_texture = "[Character.GetPortrait]" }`;

function preview(source, flags = new Map()) {
  const gui = compileGui([{ path: 'gui/panel.gui', text: source }]);
  const state = previewState(flags);
  const expanded = gui.expand(gui.roots[0].id, { descend: previewBranches(state) });
  const { root, diagnostics } = bindGui(expanded.root, { state });
  const named = [];
  const portraits = [];
  function visit(node, parent) {
    if (node.name) named.push(node.name);
    if (node.placeholder === 'portrait') portraits.push(parent.name);
    node.children.forEach(child => visit(child, node));
  }
  visit(root);
  return { named, portraits, state, diagnostics };
}

describe('offline character slots', () => {
  const panel = `widget = {
    container = {
      widget = {
        name = Side
        visible = "[${variable('side')}.IsSet]"
        datacontext = "[${character('side')}]"
        ${portrait}
      }
    }
    icon = { name = SideSilhouette visible = "[Not(${variable('side')}.IsSet)]" }
    button = { name = AddSide visible = "[Not(${variable('side')}.IsSet)]" }
    widget = { name = Lead datacontext = "[${character('lead')}]" ${portrait} }
    textbox = { name = LeadLabel visible = "[${variable('lead')}.IsSet]" }
    button = { name = AddLead visible = "[Not(${variable('lead')}.IsSet)]" }
    textbox = { name = Unknown visible = "[${variable('unrelated')}.IsSet]" }
  }`;

  it('fills the unguarded focal slot and keeps the other slot empty across nested conditions', () => {
    const result = preview(panel);
    expect(result.named).toEqual(['SideSilhouette', 'AddSide', 'Lead', 'LeadLabel', 'Unknown']);
    expect(result.portraits).toEqual(['Lead']);
    expect([...result.state.defaults]).toEqual([[variable('side'), 'unset'], [variable('lead'), 'set']]);
    expect([...result.state.choices.get(variable('lead'))]).toEqual(['set', 'unset']);
    expect(result.state.choices.has(variable('unrelated'))).toBe(false);
  });

  it('reflects a changed slot state in the portrait, silhouette, label and button', () => {
    const result = preview(panel, new Map([[variable('lead'), 'unset'], [variable('side'), 'set']]));
    expect(result.named).toEqual(['Side', 'AddLead', 'Unknown']);
    expect(result.portraits).toEqual(['Side']);
  });

  it('only displays the normal frame for a representative portrait', () => {
    const result = preview(`widget = {
      icon = { name = Common visible = "[Not(Character.IsHistorical)]" }
      icon = { name = Historical visible = "[And( Character.IsHistorical, StringIsEmpty(Character.GetHistoricalUrl) )]" }
      icon = { name = WithLink visible = "[And(Character.IsHistorical, Not(StringIsEmpty(Character.GetHistoricalUrl)))]" }
    }`);
    expect(result.named).toEqual(['Common']);
    expect(result.diagnostics).toEqual([]);
  });
});
