use std::{
    fs::{self, OpenOptions},
    io::{ErrorKind, Write},
    path::Path,
};
use tauri::{
    ipc::{InvokeBody, Request},
    WebviewWindow,
};
use tauri_plugin_dialog::{DialogExt, FilePath};

fn write_new_zip(path: &Path, contents: &[u8]) -> Result<(), &'static str> {
    if !path
        .extension()
        .and_then(|extension| extension.to_str())
        .is_some_and(|extension| extension.eq_ignore_ascii_case("zip"))
    {
        return Err("invalid_destination");
    }
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(|error| match error.kind() {
            ErrorKind::AlreadyExists => "destination_exists",
            _ => "write_failed",
        })?;
    if file
        .write_all(contents)
        .and_then(|()| file.sync_all())
        .is_err()
    {
        drop(file);
        let _ = fs::remove_file(path);
        return Err("write_failed");
    }
    Ok(())
}

#[tauri::command]
pub async fn save_diagnostics_zip(
    window: WebviewWindow,
    request: Request<'_>,
) -> Result<bool, &'static str> {
    let InvokeBody::Raw(contents) = request.body() else {
        return Err("invalid_archive");
    };
    if !contents.starts_with(b"PK\x03\x04") {
        return Err("invalid_archive");
    }
    let selected = window
        .dialog()
        .file()
        .set_parent(&window)
        .set_file_name("remis-diagnostics.zip")
        .add_filter("ZIP", &["zip"])
        .blocking_save_file();
    match selected {
        Some(FilePath::Path(path)) => {
            write_new_zip(&path, contents)?;
            Ok(true)
        }
        Some(FilePath::Url(_)) => Err("invalid_destination"),
        None => Ok(false),
    }
}

#[cfg(test)]
mod tests {
    use super::write_new_zip;
    use std::{
        env, fs,
        time::{SystemTime, UNIX_EPOCH},
    };

    #[test]
    fn saves_new_zip_and_keeps_an_existing_file_intact() {
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let directory =
            env::temp_dir().join(format!("remis-diagnostics-{}-{stamp}", std::process::id()));
        fs::create_dir(&directory).unwrap();
        let path = directory.join("诊断.ZIP");
        let contents = b"PK\x03\x04diagnostics";
        let first_write = write_new_zip(&path, contents);
        let second_write = write_new_zip(&path, b"PK\x03\x04different");
        let written = fs::read(&path);
        let non_zip = write_new_zip(&directory.join("diagnostics.txt"), contents);
        fs::remove_file(path).unwrap();
        fs::remove_dir(directory).unwrap();
        assert_eq!(first_write, Ok(()));
        assert_eq!(second_write, Err("destination_exists"));
        assert_eq!(written.unwrap(), contents);
        assert_eq!(non_zip, Err("invalid_destination"));
    }
}
