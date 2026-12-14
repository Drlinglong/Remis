import { describe, expect, it } from 'vitest';
import { compileGui } from '../compiler/index.js';
import { bindGui, previewBranches } from './bindGui.js';
import { previewState } from './previewState.js';

function preview(source, flags = {}) {
  const gui = compileGui([{ path: 'gui/panel.gui', text: source }]);
  const state = previewState(new Map(Object.entries(flags)));
  const expanded = gui.expand(gui.roots.at(-1).id, { descend: previewBranches(state) });
  const strings = new Map([['INITIAL', 'Welcome'], ['ACTIVE', 'Details']]);
  const bound = bindGui(expanded.root, { state, strings });
  return { state, expanded, bound, labels: bound.root.children.map(child => child.text) };
}

describe('panel preview conditions', () => {
  it('selects mutually exclusive filter highlights and the local unset string', () => {
    const gui = `window = {
      textbox = { visible = "[And(Not(GetVariableSystem.Exists('a')), Not(GetVariableSystem.Exists('b')))]" raw_text = All }
      textbox = { visible = "[And(GetVariableSystem.Exists('a'), Not(GetVariableSystem.Exists('b')))]" raw_text = Base }
      textbox = { visible = "[And(Not(GetVariableSystem.Exists('a')), GetVariableSystem.Exists('b'))]" raw_text = Extra }
      textbox = { text = "[Select_CString(EqualTo_string(GetVariableSystem.Get('filter'), 'None'), Localize('INITIAL'), GetVariableSystem.Get('filter'))]" }
    }`;
    expect(preview(gui).labels).toEqual(['All', 'Welcome']);
    expect(preview(gui, { a: true }).labels).toEqual(['Base', 'Welcome']);
    expect(preview(gui, { b: true }).labels).toEqual(['Extra', 'Welcome']);
    expect(previewState().visible("[And(Unknown(A), GetVariableSystem.Exists('b'))]", 1)).toBeUndefined();
  });

  it('passes the correct static icon to each individual building filter', () => {
    const gui = compileGui([{ path: 'gui/test.gui', text: `widget = {
      widget = { datacontext = "[GetBuildingType('farm')]"
        icon = { texture = "[BuildingType.GetIcon]" }
        icon = { datacontext = "[GetBuildingType('mine')]" texture = "[BuildingType.GetIcon]" }
      }
      widget = { datacontext = "[GetBuildingType('mine')]" icon = { texture = "[BuildingType.GetIcon]" } }
    }` }]);
    const { root } = gui.expand(gui.roots[0].id);
    const { root: bound } = bindGui(root, { buildingIcons: new Map([['farm', 'gfx/farm.dds']]) });
    expect(bound.children[0].children[0].props.texture).toBe('gfx/farm.dds');
    expect(bound.children[0].children[1].placeholder).toBe('dynamic');
    expect(bound.children[1].children[0].placeholder).toBe('dynamic');
  });

  it('opens the requested panel and checks final visibility before expanding nested controls', () => {
    const gui = `type cycle = widget { cycle = {} }
      window = {
        visible = "[GetVariableSystem.Exists('open')]"
        widget = { cycle = {} visible = yes visible = "[GetVariableSystem.Exists('detail')]" }
        textbox = { visible = "[Not(GetVariableSystem.Exists('detail'))]" raw_text = INITIAL }
      }`;
    const initial = preview(gui);
    expect(initial.labels).toEqual(['Welcome']);
    expect(initial.expanded.diagnostics).toEqual([]);
    expect([...initial.state.choices.keys()]).toEqual(['detail']);
    expect(preview(gui, { detail: true }).expanded.diagnostics).toContainEqual(
      expect.objectContaining({ code: 'control_cycle' }));
  });

  it('chooses literal values in both text and layout without running click handlers', () => {
    const gui = `window = {
      textbox = { text = "[SelectLocalization(GetVariableSystem.HasValue('mode','more'), 'ACTIVE', 'INITIAL')]" }
      textbox = { raw_text = "[AddLocalizationIf(GetVariableSystem.HasValue('mode','more'), 'ACTIVE')]" }
      button = { visible = "[GetVariableSystem.HasValue('mode','more')]" text = ACTIVE }
      button = { visible = "[GetVariableSystem.HasValue('mode','none')]" text = INITIAL }
      onclick = "[GetVariableSystem.Set('mode','more')]"
    }`;
    const initial = preview(gui);
    expect(initial.labels).toEqual(['Welcome', '']);
    expect([...initial.state.choices.get('mode')]).toEqual(['more', 'none']);
    expect(preview(gui, { mode: 'more' }).labels).toEqual(['Details', 'Details', 'Details']);
  });

  it('previews one tab and one numeric variant at a time', () => {
    const gui = `widget = {
      textbox = { visible = "[InformationPanel.IsTabSelected('one')]" raw_text = First }
      textbox = { visible = "[InformationPanel.IsTabSelected('two')]" raw_text = Second }
      textbox = { visible = "[EqualTo_CFixedPoint(Scope.GetValue, '(CFixedPoint)1')]" raw_text = Basic }
      textbox = { visible = "[EqualTo_CFixedPoint(Scope.GetValue, '(CFixedPoint)3')]" raw_text = Advanced }
    }`;
    const initial = preview(gui);
    expect(initial.labels).toEqual(['First', 'Basic']);
    expect(initial.state.defaults.get('Scope.GetValue')).toBe('1');
    expect(preview(gui, { 'InformationPanel.IsTabSelected': 'two', 'Scope.GetValue': '3' }).labels)
      .toEqual(['Second', 'Advanced']);
  });

  it('uses the same literal to select a calendar label and one threshold style', () => {
    const state = previewState();
    const path = "AccessPlayer.MakeScope.ScriptValue('cycle')";
    expect(state.textKey(`AddLocalizationIf(EqualTo_CFixedPoint(${path}, '(CFixedPoint)0'), 'FIRST')`)).toBe('FIRST');
    expect(state.textKey(`AddLocalizationIf(EqualTo_CFixedPoint(${path}, '(CFixedPoint)1'), 'NEXT')`)).toBe('');
    expect(state.numbers.get(path)).toBe('0');
    const limit = name => `[${name}_int32(FixedPointToInt(${path}), '(int32)50')]`;
    expect(state.visible(limit('GreaterThan'), 1)).toBe(false);
    expect(state.visible(limit('LessThan'), 1)).toBe(true);
    expect(previewState(new Map([[path, '51']])).visible(limit('GreaterThan'), 1)).toBe(true);
    expect(state.visible("[GetPlayer.IsValid]", 1)).toBeUndefined();
  });

  it('selects only the inverse for paired unknown tests and keeps unrelated expressions visible', () => {
    const result = preview(`window = {
      textbox = { visible = "[ScriptedGui.IsValid(A)]" raw_text = Active }
      textbox = { visible = "[Not(ScriptedGui.IsValid(A))]" raw_text = Disabled }
      textbox = { visible = "[ScriptedGui.IsValid(B)]" raw_text = "[Unknown.GetLabel]" }
    }`);
    expect(result.labels).toEqual(['Disabled', '[Unknown.GetLabel]']);
    expect(result.bound.diagnostics.map(d => d.code)).toContain('runtime-expression');
  });

  it('shows the empty state of a game list without expanding the item template', () => {
    const result = preview(`window = {
      textbox = { visible = "[IsDataModelEmpty(Player.GetCards)]" raw_text = Empty }
      textbox = { visible = "[GreaterThan_int32(GetDataModelSize(Player.GetCards), '(int32)0')]" raw_text = Full }
      flowcontainer = { item = { textbox = { raw_text = Card } } datamodel = "[Player.GetCards]" }
    }`);
    expect(result.labels).toEqual(['Empty', undefined]);
    expect(result.expanded.root.children.at(-1).children[0].children).toEqual([]);
    expect(result.bound.diagnostics.map(d => d.code)).toContain('runtime-datamodel');
  });
});
