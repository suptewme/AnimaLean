//! Native hot paths for AnimaLean.
//!
//! The Python layer keeps the UI and orchestration; decoding, packing,
//! quantisation and hashing live here and release the GIL while working.

mod hash;
mod image;
mod palette;
mod sprite;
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
    Ok(())
}
