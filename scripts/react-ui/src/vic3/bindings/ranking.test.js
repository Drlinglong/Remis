import { describe, expect, it } from 'vitest';
import { compileGui } from '../compiler/index.js';
import { bindGui, previewBranches } from './bindGui.js';
import { previewState } from './previewState.js';
import { prepareRanking } from './ranking.js';
import { colorOf } from '../textures/sprites.js';
import { measureScene } from '../scene.js';

const source = `window = {
  widget = { visible = "[GetVariableSystem.Exists('metric')]"
    textbox = { text = "[JoinText(' ', Localize(Concatenate('label_', GetVariableSystem.Get('metric'))), Localize('summary'))]" }
  }
  button = { text = label_a icon = { visible = "[GetVariableSystem.HasValue('metric', 'a')]" } }
  button = { text = label_b icon = { visible = "[GetVariableSystem.HasValue('metric', 'b')]" } }
  vbox = { visible = "[GetVariableSystem.Exists('metric')]"
    dynamicgridbox = {
      datamodel = "[GetGlobalList(Concatenate('ranks_', GetVariableSystem.Get('metric')))]"
      item = { flowcontainer = {
        datacontext = "[Scope.GetCountry]"
        widget = { textbox = {
          min_width = "[FixedPointToFloat(Country.MakeScope.Var(Concatenate('width_', GetVariableSystem.Get('metric'))).GetValue)]"
          max_width = "[FixedPointToFloat(Country.MakeScope.Var(Concatenate('width_', GetVariableSystem.Get('metric'))).GetValue)]"
          raw_text = "[Localize(Concatenate('values_', GetVariableSystem.Get('metric')))]"
          background = { color = "[Country.GetMapColor]" }
        } }
        textbox = { raw_text = "[Country.GetFlagTextIcon]" }
      } }
    }
  }
}`;
const gui = compileGui([{ path: 'gui/test.gui', text: source }]);
const strings = new Map([
  ['label_a', 'Output'], ['label_b', 'Rates'], ['summary', 'ranking'],
  ['values_a', "@money![Country.MakeScope.Var('volume').GetValue|vD]"],
  ['values_b', "[Country.MakeScope.Var('percent').GetValue|v%]"],
]);
function build(id, labels = strings) {
  const flags = new Map(id ? [['metric', id]] : []);
  const state = previewState(flags);
  const { root } = gui.expand(gui.roots[0].id, { descend: previewBranches(state, true) });
  const ranking = prepareRanking(root, state, flags, labels);
  const bound = bindGui(root, { state, strings: labels });
  return { ...bound, ranking, strings: labels, defaults: state.defaults };
}

describe('country ranking preview', () => {
  it('uses the local title, value template, highlight, flag and tint for the selected metric', () => {
    const { root, ranking } = build();
    expect(ranking.current).toBe('a');
    expect(root.children[0].children[0].text).toBe('Output ranking');
    expect(root.children[1].children).toHaveLength(1);
    expect(root.children[2].children).toHaveLength(0);
    const items = root.children.at(-1).children[0].children;
    expect(items).toHaveLength(20);
    expect(new Set(items.map(item => item.sampleRow.tag)).size).toBe(20);
    const bars = items.map(item => item.children[0].children[0].children[0]);
    expect(bars[0].text).toMatch(/^@money!\d+\.\dM/);
    expect(colorOf(bars[0].children[0].props.color)).not.toEqual([1, 1, 1, 1]);
    expect(bars[0].props.min_width).toBe('950');
    expect(Number(bars.at(-1).props.min_width)).toBeLessThan(950);
    expect(items[0].children[0].children[1].text).toMatch(/^@remis_flag_/);
    const alternate = build('b');
    expect(alternate.root.children[0].children[0].text).toBe('Rates ranking');
    expect(alternate.ranking.rows[0].label).toMatch(/%$/);
    expect(build().ranking.rows).toEqual(ranking.rows);
  });

  it('removes example rows when reading is turned off, retaining the source model', () => {
    const scene = build();
    const view = enabled => measureScene(scene, { enabled, context: { measureText: t => ({ width: t.length * 8 }) } });
    const grid = enabled => view(enabled).boxes.find(box => box.node.kind === 'dynamicgridbox');
    expect(grid(true).children).toHaveLength(20);
    expect(grid(false).children).toHaveLength(0);
    expect(grid(false).node.props.datamodel).toContain('GetGlobalList');
    expect(grid(true).children).toHaveLength(20);
  });

  it('does not populate unknown models or missing value templates', () => {
    const labels = new Map(strings);
    labels.delete('values_a');
    expect(build('a', labels).ranking).toBeNull();
    const state = previewState();
    const { root } = gui.expand(gui.roots[0].id);
    root.children.at(-1).children[0].props.datamodel = '[Country.OtherList]';
    expect(prepareRanking(root, state, new Map(), strings)).toBeNull();
  });
});
