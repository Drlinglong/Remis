// Illustrative swatches and compact flags for the offline reader. These are
// fictional samples, independent of the ranks, dates and flags in a save.
export const sampleCountries = [
  ['GBR', '#b34b50', 'union'], ['FRA', '#4279b5', 'v', '#203d8b', '#fff8e9', '#d33f47'],
  ['RUS', '#579668', 'h', '#f5f4ec', '#3766ac', '#ba3f40'], ['USA', '#5b75a3', 'stripes'],
  ['AUS', '#b98e67', 'h', '#d33440', '#fffbef', '#d33440'], ['PRU', '#475f87', 'h', '#17191e', '#fbf6e8', '#17191e'],
  ['SPA', '#c77b3b', 'h', '#a92836', '#ffcb36', '#a92836'], ['JAP', '#a26479', 'sun'],
  ['SWE', '#458498', 'cross', '#0c6594', '#ffce2f'], ['BEL', '#ad8e4b', 'v', '#1c1d21', '#ffd436', '#db3540'],
  ['NET', '#b35d36', 'h', '#b02b36', '#fff8e9', '#274483'], ['DEN', '#b35953', 'cross', '#bd1537', '#fff8e9'],
  ['NOR', '#586c9d', 'cross', '#bf2343', '#163967', '#fff8e9'], ['BRZ', '#548855', 'diamond'],
  ['SWI', '#af5253', 'plus'], ['HUN', '#518783', 'h', '#bf3747', '#f5f6ed', '#427751'],
  ['ARG', '#5794bf', 'h', '#7ab8e8', '#fff8e9', '#7ab8e8'], ['FIN', '#608a9e', 'cross', '#fff8e9', '#204b8a'],
  ['IRE', '#509774', 'v', '#11946f', '#fff8e9', '#ed8730'], ['ITA', '#578d64', 'v', '#17855b', '#fff8e9', '#c73340'],
];

export function sampleFlagToken(index) {
  return '@remis_flag_' + sampleCountries[index % sampleCountries.length][0].toLowerCase() + '!';
}

export function includeSampleFlags(base, strings) {
  const index = new Map(base);
  for (const [i, country] of sampleCountries.entries()) {
    const key = sampleFlagToken(i).slice(1, -1);
    const node = { kind: 'iconsize', props: { size: ['32', '20'] }, children: [],
      sampleFlag: country, flagTitle: strings?.get(country[0]) || country[0] };
    index.set(key, new Map([[20, node]]));
  }
  return index;
}
