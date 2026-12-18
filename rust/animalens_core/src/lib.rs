//! Native hot paths for AnimaLean.
//!
//! The Python layer keeps the UI and orchestration; decoding, packing,
//! quantisation and hashing live here and release the GIL while working.

mod compose;
mod detect;
mod encode;
mod hash;
mod image;
mod matrix;
mod pacing;
mod palette;
mod payload;
mod png;
mod polish;
mod sprite;
mod textgen;
mod trim;

use pyo3::prelude::*;

#[pymodule]
fn animalens_core(_py: Python<'_>, module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("__version__", env!("CARGO_PKG_VERSION"))?;
    module.add_function(wrap_pyfunction!(hash::blake3_hex, module)?)?;
    module.add_function(wrap_pyfunction!(hash::blake3_hex_many, module)?)?;
    module.add_function(wrap_pyfunction!(sprite::optimal_grid, module)?)?;
    module.add_function(wrap_pyfunction!(sprite::pack_offsets, module)?)?;
    module.add_function(wrap_pyfunction!(palette::quantise_rows, module)?)?;
    module.add_function(wrap_pyfunction!(image::resize_rgba, module)?)?;
    module.add_function(wrap_pyfunction!(image::montage_rgba, module)?)?;
    module.add_function(wrap_pyfunction!(trim::alpha_bounds, module)?)?;
    module.add_function(wrap_pyfunction!(polish::clean_alpha, module)?)?;
    module.add_function(wrap_pyfunction!(polish::flatten_rgba, module)?)?;
    module.add_function(wrap_pyfunction!(polish::pad_rgba, module)?)?;
    module.add_function(wrap_pyfunction!(detect::sniff_bytes, module)?)?;
    module.add_function(wrap_pyfunction!(detect::parse_version, module)?)?;
    module.add_function(wrap_pyfunction!(detect::version_is_newer, module)?)?;
    module.add_function(wrap_pyfunction!(payload::extract_base64_images, module)?)?;
    module.add_function(wrap_pyfunction!(
        payload::extract_first_base64_image,
        module
    )?)?;
    module.add_function(wrap_pyfunction!(pacing::even_indices, module)?)?;
    module.add_function(wrap_pyfunction!(pacing::median_delay, module)?)?;
    module.add_function(wrap_pyfunction!(pacing::delay_for_fps, module)?)?;
    module.add_function(wrap_pyfunction!(pacing::sample_step, module)?)?;
    module.add_function(wrap_pyfunction!(matrix::compatibility_reasons, module)?)?;
    module.add_function(wrap_pyfunction!(matrix::plan_grid, module)?)?;
    module.add_function(wrap_pyfunction!(matrix::tile_offsets, module)?)?;
    module.add_function(wrap_pyfunction!(matrix::fit_inside, module)?)?;
    module.add_function(wrap_pyfunction!(matrix::byte_overflow_message, module)?)?;
    module.add_function(wrap_pyfunction!(matrix::clamp_span, module)?)?;
    module.add_function(wrap_pyfunction!(matrix::parse_colour, module)?)?;
    module.add_function(wrap_pyfunction!(matrix::fit_size, module)?)?;
    module.add_function(wrap_pyfunction!(matrix::fps_step, module)?)?;
    module.add_function(wrap_pyfunction!(compose::grid_rgba, module)?)?;
    module.add_function(wrap_pyfunction!(compose::index_plane, module)?)?;
    module.add_function(wrap_pyfunction!(encode::write_gif, module)?)?;
    module.add_function(wrap_pyfunction!(encode::png_data_uri, module)?)?;
    module.add_function(wrap_pyfunction!(encode::encode_rgba_png, module)?)?;
    module.add_function(wrap_pyfunction!(encode::encode_rgba, module)?)?;
    module.add_function(wrap_pyfunction!(encode::svg_document, module)?)?;
    module.add_function(wrap_pyfunction!(encode::compression_steps, module)?)?;
    module.add_function(wrap_pyfunction!(encode::write_sheet_png, module)?)?;
    module.add_function(wrap_pyfunction!(encode::write_apng, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_css, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_html, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_react, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_vue, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_svelte, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_godot, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_unity, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_angular, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_sprite_json, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_lottie, module)?)?;
    module.add_function(wrap_pyfunction!(textgen::build_json_base64, module)?)?;
    Ok(())
}
