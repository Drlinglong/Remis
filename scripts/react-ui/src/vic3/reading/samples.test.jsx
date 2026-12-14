import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MantineProvider } from '@mantine/core';
import { makeReader, splitVariables, variableDelta } from './samples';
import { useReadingMode } from './useSamples';
import { ReadingCells, ReadingToggle } from '../../components/proofreading/Vic3ReadingMode';
import { getProofreadingDraftPatches, getBracketVariableWarnings } from '../../components/proofreading/proofreadingEntryState';

const from = '[ROOT.GetCountry.GetName]';
const to = "[SCOPE.sCountry('host').GetNameNoFlag|v]";
const sentence = from + '[ROOT.GetCountry.GetRuler.GetPrimaryRoleTitle][ROOT.GetCountry.GetRuler.GetFullName]前往'
  + to + "的[SCOPE.sCountry('host').GetCapital.GetCityHubName]进行访问。";

describe('Vic3 reading samples', () => {
  it('resolves a missing plural from its concept while keeping unrelated references open', () => {
    const reader = makeReader({ strings: new Map([['concept_quest', '任务'], ['POPULARITY_LIKED', '喜爱']]) });
    expect(reader.text("目前没有可接受的[Concept('concept_quest', '$concept_quests|q$')]")).toBe('目前没有可接受的任务');
    const missing = "[Concept('concept_quest', '$unknown|q$')]";
    expect(reader.text(missing)).toBe(missing);
    expect(reader.text('[LabelingHelper.GetLabelForPopularityCFixedPoint(Character.GetPopularity)] ([Character.GetPopularity|+0])'))
      .toBe('喜爱 (+25)');
    expect(reader.text('[Character.GetCountry.GetFlagTextIcon]')).toBe('英国');
  });

  it('keeps hero and companion names separate even when both reference Character.GetFirstName', () => {
    const reader = makeReader({ flagIcons: true });
    const one = reader.parts('[Character.GetFirstName]', { name: 'first', index: 0 })[0];
    const two = reader.parts('[Character.GetFirstName]', { name: 'next', index: 1 })[0];
    expect(one.text).not.toBe(two.text);
    expect(one.key).not.toBe(two.key);
    expect(one.raw).toBe(two.raw);
    expect(reader.text('[Character.GetCountry.GetFlagTextIcon]')).toBe('@remis_flag_gbr!');
  });

  it('associates properties by subject, across source and reordered translation', () => {
    const reader = makeReader();
    expect(reader.text(sentence)).toBe('英国国王乔治五世前往法国的巴黎进行访问。');
    expect(reader.text(to + '和' + from + '与' + to)).toBe('法国和英国与法国');
    expect(reader.text('英国[ROOT.GetCountry.GetRuler.GetLastName]')).toBe('英国温莎');
    expect(reader.text('[ROOT.GetCountry.GetRuler.GetHerHis]的荣誉')).toBe('他的荣誉');
    expect(reader.text("[SCOPE.sC('host').GetName]的[SCOPE.sCountry('host').GetCapital.GetName]")).toBe('法国的法兰西岛');
    const customized = makeReader({ values: { "[SCOPE.sCountry('host').GetName]": '比利时' } });
    expect(customized.text(to + "[SCOPE.sC('host').GetNameNoFormatting]")).toBe('比利时比利时');
    expect(variableDelta(to, "[SCOPE.sC('host').GetNameNoFormatting]")).toHaveLength(2);
    expect(makeReader().text('[国家名1][变量1的头衔][变量1人物名]前往[国家名2]的[城市名]进行访问。'))
      .toBe('英国国王乔治五世前往法国的巴黎进行访问。');
    expect(makeReader().text("[SCOPE.sCharacter('a').GetFirstName]·[SCOPE.sCharacter('b').GetLastName]"))
      .toBe('乔治·杜邦');
  });

  it('separates tooltip arguments from visible phrases, and looks up named definitions', () => {
    const text = "#tooltippable;tooltip:[GetPlayer.GetTooltipTag],law_tt [GetLawType('law_total_separation').GetName]#!";
    const reader = makeReader({ strings: new Map([['law_total_separation', '完全分离']]) });
    expect(reader.text(text)).toBe('#tooltippable;tooltip 完全分离#!');
    expect(variableDelta(text, text.replace('[GetPlayer.GetTooltipTag]', ''))).toEqual([['[GetPlayer.GetTooltipTag]', -1]]);
    expect(reader.text("[SCOPE.sCharacter('one').GetFirstName][SCOPE.sCharacter('two').GetCustom('getSheHeAADG')]"))
      .toBe('乔治她');
    expect(reader.text("[SCOPE.sCountry('a b').GetName][SCOPE.sCountry('ab').GetName]")).toBe('英国法国');
  });

  it('keeps literal lexemes, unknown functions, malformed text and custom values separate', () => {
    const raw = "[SelectLocalization(If('[X]'), 'a', 'b')]";
    const values = { [raw]: '<script>[COUNTRY.GetName]</script>', '$MY_KEY$': '宝石' };
    expect(makeReader().text(raw + '$MY_KEY$[Unclosed')).toBe(raw + '$MY_KEY$[Unclosed');
    expect(makeReader({ values }).text(raw + '$MY_KEY$')).toBe(values[raw] + '宝石');
    const text = '\\[COUNTRY.GetName] $PRICE|v$ ' + raw + '[abc';
    expect(splitVariables(text).map(p => p.text).join('')).toBe(text);
    expect(splitVariables(text).filter(p => p.raw).map(p => p.raw)).toEqual(['$PRICE|v$', raw]);
    expect(variableDelta(from + from + to, to + from + '$NAME$')).toEqual([[from, -1], ['$NAME$', 1]]);
    expect(makeReader().text("[SCOPE.sMystery('country').GetName]")).toBe("[SCOPE.sMystery('country').GetName]");
  });

  it('uses editable HUD examples and respects numeric conditions for the visible panel', () => {
    const path = "AccessPlayer.MakeScope.ScriptValue('bar')";
    const reader = makeReader({ numbers: new Map([[path, '50']]), values: { '[TimeKeeper.GetDayOfWeek]': '周五' } });
    expect(reader.text('[TimeKeeper.GetCurrentDate.GetString] [TimeKeeper.GetDayOfWeek]')).toBe('1836年1月1日 周五');
    expect(reader.text("[TimeKeeper.GetCurrentDate.Format('y年 m月 d日')]")).toBe('1836年 1月 1日');
    expect(reader.text(`[${path}|1]%`)).toBe('50%');
    expect(reader.text('[Country.CalcUsedConstruction|0]/[Country.CalcBaseConstructionSpeed|0]')).toBe('25/40');
    expect(reader.text('[Country.SomeUnknownMethod]')).toBe('[Country.SomeUnknownMethod]');
  });

  it('keeps numeric formatting and distinguishes separate dollar variables', () => {
    const reader = makeReader();
    expect(reader.text('$COUNTRY$与$TARGET_COUNTRY$的差值$COMPARATOR$$TARGET_VALUE|0v$')).toBe('英国与法国的差值大于25');
    expect(reader.text('$VALUE|=+0%$')).toBe('+40%');
    expect(makeReader().text('[JournalEntry.GetCurrentBarProgress(ScriptedProgressBar.Self)|%]')).toBe('25%');
    expect(makeReader({ values: { '$NUM$': '一百' } }).text('$NUM|v$')).toBe('一百');
  });
});

function Harness({ row, change, available, rows }) {
  const reading = useReadingMode(available, 'zh', '', rows);
  return (
    <MantineProvider>
      <ReadingToggle reading={reading} />
      <ReadingCells reading={reading} row={row}>
        <textarea value={row.final_value} onChange={change} />
      </ReadingCells>
    </MantineProvider>
  );
}

describe('proofreading isolation', () => {
  afterEach(() => {
    localStorage.removeItem('remis.vic3.reading.samples.v1');
    vi.restoreAllMocks();
  });
  it('reads references from each column of the current file without sharing its translations', () => {
    const row = { key: 'visit', row_type: 'translation', source_value: '$hall$', ai_value: '$hall$', final_value: '$hall$' };
    const hall = { key: 'hall', row_type: 'translation', source_value: 'Assembly', ai_value: '集会', final_value: '议会' };
    render(<Harness row={row} rows={[row, hall]} available change={vi.fn()} />);
    fireEvent.click(screen.getByLabelText('Vic3 试读'));
    expect(screen.getAllByTitle('$hall$').map(el => el.textContent)).toEqual(['Assembly', '集会', '议会']);
  });
  it('changes the visible sentence across columns without editing, warning or dirtying a row', () => {
    const show = HTMLDialogElement.prototype.showModal;
    HTMLDialogElement.prototype.showModal = function () { this.open = true; };
    try {
      const change = vi.fn();
      const row = Object.freeze({ source_value: sentence, ai_value: to, final_value: sentence,
        baseline_value: sentence, editable: true, row_type: 'translation' });
      const result = render(<Harness row={row} change={change} available />);
      fireEvent.click(screen.getByLabelText('Vic3 试读'));
      expect(result.container.textContent).toContain('英国国王乔治五世前往法国的巴黎进行访问。');
      fireEvent.mouseEnter(screen.getAllByTitle(to)[0]);
      expect(screen.getAllByTitle(to).map(el => el.dataset.matched)).toEqual(['true', 'true', 'true']);
      expect(screen.getAllByTitle(from)[0]).toHaveAttribute('data-matched', 'false');
      fireEvent.mouseLeave(screen.getAllByTitle(to)[0]);
      fireEvent.click(screen.getAllByTitle(to)[0]);
      fireEvent.change(screen.getByLabelText('试读时显示为'), { target: { value: '比利时' } });
      fireEvent.click(screen.getByText('应用'));
      expect(screen.getAllByTitle(to).every(el => el.textContent === '比利时')).toBe(true);
      fireEvent.click(screen.getByText('编辑译文'));
      expect(screen.getByRole('textbox')).toHaveValue(sentence);
      expect(change).not.toHaveBeenCalled();
      expect(getProofreadingDraftPatches([row])).toEqual([]);
      expect(getBracketVariableWarnings([row])).toEqual([]);
      result.rerender(<Harness row={row} change={change} available={false} />);
      expect(screen.queryByLabelText('Vic3 试读')).not.toBeInTheDocument();
      expect(screen.queryByText('比利时')).not.toBeInTheDocument();
    } finally { HTMLDialogElement.prototype.showModal = show; }
  });
});
