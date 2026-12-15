//! Content hashing. Releases the GIL while reading so the UI thread can run.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use rayon::prelude::*;
use std::fs::File;
use std::io::{BufReader, Read};

const CHUNK: usize = 1 << 20;

fn hash_path(path: &str) -> Result<String, std::io::Error> {
    let file = File::open(path)?;
    let mut reader = BufReader::with_capacity(CHUNK, file);
    let mut hasher = blake3::Hasher::new();
    let mut buffer = vec![0u8; CHUNK];
    loop {
        let read = reader.read(&mut buffer)?;
        if read == 0 {
            break;
        }
        hasher.update(&buffer[..read]);
    }
    Ok(hasher.finalize().to_hex().to_string())
}

#[pyfunction]
pub fn blake3_hex(py: Python<'_>, path: &str) -> PyResult<String> {
    let owned = path.to_owned();
    py.allow_threads(move || hash_path(&owned))
        .map_err(|error| PyValueError::new_err(format!("cannot hash {path}: {error}")))
}

#[pyfunction]
pub fn blake3_hex_many(py: Python<'_>, paths: Vec<String>) -> PyResult<Vec<Option<String>>> {
    Ok(py.allow_threads(move || {
        paths
            .par_iter()
            .map(|path| hash_path(path).ok())
            .collect()
    }))
}
