import { compileGui } from './compiler/index.js';

const sampleGui = 'template reading_style { using = body_size multiline = yes autoresize = yes }\n'
  + 'template body_size { fontsize = 23 }\n'
  + 'types correspondence {\n'
  + '  type dispatch = window {\n'
  + '    flowcontainer = {\n'
  + '      resizeparent = yes direction = vertical margin = { 44 40 } spacing = 20\n'
  + '      textbox = { fontsize = 30 default_format = "#header" text = DELEGATION_TITLE }\n'
  + '      block "message" { textbox = { text = DELEGATION_EMPTY } }\n'
  + '    }\n'
  + '  }\n'
  + '}\n'
  + 'dispatch = {\n'
  + '  name = "diplomatic_visit"\n'
  + '  blockoverride "message" {\n'
  + '    textbox = { name = "description" using = reading_style minimumsize = { 540 -1 } maximumsize = { 540 -1 } text = DELEGATION_VISIT }\n'
  + '  }\n'
  + '}\n';

const ruler = '[ROOT.GetCountry.GetRuler.';
const host = "[SCOPE.sCountry('host').";
export const visit = '[ROOT.GetCountry.GetName]' + ruler + 'GetPrimaryRoleTitle]' + ruler + 'GetFullName]前往'
  + host + 'GetName]的' + host + 'GetCapital.GetCityHubName]进行访问。';
export const visitEnglish = 'The delegation from [ROOT.GetCountry.GetName], led by ' + ruler + 'GetPrimaryRoleTitle] '
  + ruler + 'GetFullName], will visit ' + host + 'GetCapital.GetCityHubName] in ' + host + 'GetName].';

export function demoCatalog() {
  const path = 'gui/visit.gui';
  const gui = compileGui([{ path, text: sampleGui }]);
  return {
    ...gui, input: {}, demo: true, events: [], available: ['simp_chinese', 'english'], modLocales: [],
    definitions: new Map([[path, sampleGui]]), readFile: async () => null,
    localization: async language => new Map([
      ['DELEGATION_TITLE', language === 'simp_chinese' ? '国事访问' : 'A state visit'],
      ['DELEGATION_VISIT', language === 'simp_chinese' ? visit : visitEnglish],
    ]),
  };
}
