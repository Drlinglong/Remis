import React, { useMemo, useState } from 'react';
import { Group, Switch, Text } from '@mantine/core';
import { makeReader, variableDelta } from '../../vic3/reading/samples';
import { SampleEditor, SampleText } from '../../vic3/reading/SampleText';
import classes from './ProofreadingEntryWorkspace.module.css';

export function ReadingToggle({ reading }) {
    const { available, active, setEnabled, zh, samples } = reading;
    if (!available) return null;
    return (
        <Group gap="xs">
            <Switch label={zh ? 'Vic3 试读' : 'Vic3 reading preview'} checked={active}
                onChange={e => setEnabled(e.currentTarget.checked)} />
            {active && <Text size="xs" c="dimmed">
                {zh ? '悬停对照变量，点击设置试读例值' : 'Hover to match variables, click to change samples'}
            </Text>}
            {samples.temporary && <Text size="xs" c="yellow">{zh ? '例值仅本次有效' : 'Session only'}</Text>}
            <SampleEditor samples={samples} zh={zh} />
        </Group>
    );
}

function readRow(row, reading, sourceLanguage) {
    // Seed from the original so reversing two countries in the translation stays visible.
    return ['source_value', 'ai_value', 'final_value'].map(field => {
        const language = field === 'source_value' && sourceLanguage ? sourceLanguage : reading.language;
        const reader = makeReader({ language, values: reading.samples.values, strings: reading.strings[field] });
        if (field !== 'source_value') reader.parts(row.source_value);
        return reader.parts(row[field]);
    });
}

export function ReadingCells({ row, reading, sourceLanguage, children }) {
    const [highlight, onHighlight] = useState(null);
    const columns = useMemo(() => reading.active ? readRow(row, reading, sourceLanguage) : null,
        [row, reading, sourceLanguage]);
    const [source, ai, final] = columns?.map((parts, index) => (
        <SampleText key={index} parts={parts} edit={reading.samples.edit} highlight={highlight} onHighlight={onHighlight} />
    )) ?? [row.source_value, row.ai_value];
    const delta = reading.active ? variableDelta(row.source_value, row.final_value) : [];
    return <>
        <div className={classes.cell}><Text className={classes.readonlyText}>{source}</Text></div>
        <div className={classes.cell}><Text className={classes.readonlyText}>{ai}</Text></div>
        <div className={classes.cell}>
            {reading.active && <div className={classes.readonlyText} style={{ marginBottom: 8 }}>
                {final}
                {delta.length > 0 && <Text size="xs" c="yellow">
                    {reading.zh ? '与原文的变量差异' : 'Variable differences from source'}
                    {delta.map(([raw, n]) => <span key={raw}> {n > 0 ? '+' : ''}{n} {raw}</span>)}
                </Text>}
            </div>}
            {reading.active ? (
                <details className={classes.readingEditor}>
                    <summary>{reading.zh ? '编辑译文' : 'Edit translation'}</summary>
                    {children}
                </details>
            ) : children}
        </div>
    </>;
}
