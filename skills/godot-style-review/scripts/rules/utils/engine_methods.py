"""Métodos que o Godot chama. O UPDATING.md do guia diz como refazer estas listas e a tabela."""

import functools
import json
from pathlib import Path

# Cada classe do Godot 4.8, com a classe mãe e os métodos virtuais que ela mesma declara.
API_PATH = Path(__file__).resolve().parent / "engine_api.json"

# Métodos virtuais do Godot 4.8 que qualquer nó ou objeto pode sobrescrever.
ENGINE_VIRTUALS = set(
    """
    _init _static_init _get _set _get_property_list _notification _property_can_revert
    _property_get_revert _to_string _validate_property _iter_init _iter_next _iter_get
    _accessibility_get_contextual_info _can_drop_data _draw _drop_data _enter_tree _exit_tree
    _finalize _get_accessibility_configuration_warnings _get_accessibility_container_name
    _get_configuration_warnings _get_cursor_shape _get_drag_data
    _get_focused_accessibility_element _get_maximum_size _get_minimum_size _get_tooltip
    _get_tooltip_auto_translate_mode_at _gui_input _has_point _initialize _input _input_event
    _integrate_forces _make_custom_tooltip _mouse_enter _mouse_exit _mouse_shape_enter
    _mouse_shape_exit _physics_process _process _ready _shortcut_input _structured_text_parser
    _unhandled_input _unhandled_key_input
    """.split()
)

# Métodos virtuais de classes específicas do Godot 4.8. Só servem para quando o script não sabe que
# classe o código estende: aí, o mesmo nome pode ser só um método privado.
CLASS_SPECIFIC_VIRTUALS = set(
    """
    _activate_feed _add_frame _allow_amends _apply_changes _backspace _begin_customize_resources
    _begin_customize_scenes _begin_handle_action _breakpoint_set_in_tree
    _breakpoints_cleared_in_tree _build _can_be_hidden _can_commit_handle_on_click
    _can_do_next_pass _can_generate_small_preview _can_handle _can_import_threaded
    _can_use_render_priority _capture _checkout_branch _clear _clear_highlighting_cache _commit
    _commit_handle _commit_subgizmos _compute_cost _confirm_code_completion _convert
    _converts_to _copy _create _create_branch _create_gizmo _create_mesh_array _create_remote
    _customize_resource _customize_scene _customize_strings _cut _deactivate_feed
    _disable_plugin _discard_file _draw_editor_gizmo _draw_port _draw_rect _draw_rect_region
    _edit _enable_plugin _end_customize_resources _end_customize_scenes
    _end_generate_apple_embedded_project _estimate_cost _execute _exists _export_begin
    _export_end _export_file _fetch _filter_code_completion_candidates _filter_neighbor
    _forward_3d_draw_over_viewport _forward_3d_force_draw_over_viewport _forward_3d_gui_input
    _forward_canvas_draw_over_viewport _forward_canvas_force_draw_over_viewport
    _forward_canvas_gui_input _generate _generate_from_path
    _generate_small_preview_automatically _get_aabb _get_allowed_size_flags_horizontal
    _get_allowed_size_flags_vertical _get_android_dependencies
    _get_android_dependencies_maven_repos _get_android_libraries
    _get_android_manifest_activity_element_contents
    _get_android_manifest_application_element_contents _get_android_manifest_element_contents
    _get_audio_mix_rate _get_audio_speaker_mode _get_bar_beats _get_beat_count
    _get_blend_shape_count _get_blend_shape_name _get_bpm _get_branch_list _get_breakpoints
    _get_build_dependencies _get_caption _get_category _get_channels _get_child_by_name
    _get_child_nodes _get_classes_used _get_code _get_component_type _get_configuration
    _get_connection_line _get_contents_minimum_size _get_current_branch_name
    _get_customization_configuration_hash _get_data _get_default_input_port _get_dependencies
    _get_depth _get_description _get_diff _get_draw_rect _get_export_features
    _get_export_option_visibility _get_export_option_warning _get_export_options
    _get_export_options_overrides _get_extensions _get_file_extensions _get_format
    _get_format_version _get_formats _get_func_code _get_gizmo_name _get_global_code
    _get_handle_name _get_handle_value _get_header _get_height _get_image _get_import_options
    _get_import_order _get_importer_name _get_input_port_count _get_input_port_default_value
    _get_input_port_name _get_input_port_type _get_internal_import_options
    _get_internal_option_update_view_required _get_internal_option_visibility
    _get_ip_modification _get_layer_data _get_layered_type _get_layers _get_length
    _get_line_diff _get_line_syntax_highlighting _get_loop_count _get_menu_options _get_message
    _get_mipmap_count _get_mix_rate _get_modified_files_data _get_name _get_option_visibility
    _get_output_port_count _get_output_port_name _get_output_port_type _get_parameter
    _get_parameter_default_value _get_parameter_list _get_playback_position _get_plugin_icon
    _get_plugin_name _get_plural_message _get_preset_count _get_preset_name
    _get_previous_commits _get_priority _get_property_count _get_property_default_index
    _get_property_name _get_property_options _get_recognized_extensions _get_remotes
    _get_resource_script_class _get_resource_type _get_resource_uid _get_return_icon_type
    _get_rid _get_save_extension _get_shader_mode _get_shader_rid _get_state _get_stream_name
    _get_stream_sampling_rate _get_structure_data _get_subgizmo_transform
    _get_supported_extensions _get_supported_languages _get_surface_count _get_tags _get_texture
    _get_unsaved_status _get_vcs_name _get_visible_name _get_width _get_window_layout
    _goto_script_line _handle_menu_selected _handle_unicode_input _handles _handles_file
    _handles_type _has_alpha _has_capture _has_filter _has_gizmo _has_loop _has_main_screen
    _has_mipmaps _has_valid_configuration _import _import_scene _instantiate
    _instantiate_playback _internal_process _is_active _is_available _is_handle_highlighted
    _is_highend _is_in_input_hotzone _is_in_output_hotzone _is_monophonic _is_node_hover_valid
    _is_parameter_read_only _is_paused _is_pixel_opaque _is_playing _is_selectable_when_hidden
    _load _load_layout_from_config _log_error _log_message _make_tooltip_for_path _make_visible
    _mix _mix_resampled _parse_begin _parse_category _parse_end _parse_file _parse_group
    _parse_property _paste _paste_primary_clipboard _play _popup_menu _post_import _post_process
    _post_process_key_value _pre_process _pressed _process_custom_fx _process_modification
    _process_modification_with_delta _process_silence _propagate_input_event _pull _push _query
    _recognize _recognize_path _redraw _remove_branch _remove_remote _rename_dependencies
    _render_callback _request_code_completion _reset_state _run _run_scene _save
    _save_external_data _save_layout_to_config _seek _set_aabb _set_audio_track
    _set_blend_shape_name _set_capacity _set_create_options _set_credentials _set_format
    _set_handle _set_normal _set_parameter _set_path_cache _set_paused _set_read_only _set_state
    _set_subgizmo_transform _set_uid _set_vertex _set_window_layout _setup_local_to_scene
    _setup_modification _setup_session _should_update_export_options _shut_down
    _skeleton_changed _stage_file _start _stop _subgizmos_intersect_frustum
    _subgizmos_intersect_ray _supports_platform _surface_get_array_index_len
    _surface_get_array_len _surface_get_arrays _surface_get_blend_shape_arrays
    _surface_get_format _surface_get_lods _surface_get_material _surface_get_primitive_type
    _surface_set_material _tag_used_streams _test_mask _tick _tile_data_runtime_update _toggle
    _toggled _unstage_file _update _update_android_prebuilt_manifest _update_cache _update_cells
    _update_layout _update_layout_and_slot _update_property _use_tile_data_runtime_update
    _validate_bone_names _value_changed _write_begin _write_end _write_frame
    """.split()
)


def is_engine_method(name: str, engine_class: str | None) -> bool | None:
    """Diz se o Godot chama o método `name` de quem estende a classe. None se não dá para saber."""
    if name in ENGINE_VIRTUALS:
        return True
    virtuals = _virtuals(engine_class)
    if virtuals is None:
        return None if name in CLASS_SPECIFIC_VIRTUALS else False
    return name in virtuals


@functools.cache
def _virtuals(engine_class: str | None) -> set[str] | None:
    """Os métodos virtuais da classe e das que ela estende. None se ela não for do Godot."""
    api = _api()
    if engine_class not in api:
        return None
    found: set[str] = set()
    while engine_class is not None:
        engine_class, virtuals = api[engine_class]
        found.update(virtuals)
    return found


@functools.cache
def _api() -> dict[str, tuple[str | None, list[str]]]:
    return json.loads(API_PATH.read_text(encoding="utf-8"))
