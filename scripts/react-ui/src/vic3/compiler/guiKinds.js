// Native engine controls and structured properties exposed as visual nodes.
export const CONTROL_KINDS = new Set(`
  active_item animation axis axis_label background button button_group buttontext cameracontrolwidget
  checkbutton colorpicker container dec_button dockable_button drag_widget draggable_behavior dropdown
  drop_target dynamicgridbox editbox editor_button editor_checkbutton editor_editbox editor_frame
  editor_icon editor_textbox editor_textinput editor_toolbar_button editor_toolbar_divider fixedgridbox
  flowcontainer gridbox hbox icon inc_button item line list margin_widget marker minimap minimap_window
  modify_texture overlappingitembox piechart pieslice plotline portrait_button progressbar
  right_click_menu_widget scrollarea scrollbar scrollbar_horizontal scrollbar_vertical scrollwidget slider
  state textbox texticon texture tooltipwidget toolbox_button toolbox_icon tooloptions_button track
  treemapchart treemapslice vbox video_icon widget window zoomarea zoomwidget
`.trim().split(/\s+/))

export const METADATA_ROOTS = new Set(['format', 'iconsize', 'textformatting', 'texticon'])
export const NON_VISUAL_BLOCKS = new Set([
  'click_modifiers', 'datacontext_from_model', 'end_sound', 'rightclick_modifiers', 'sstart_sound', 'start_sound',
  'tooltipwidget',
])
