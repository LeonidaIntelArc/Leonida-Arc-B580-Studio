#![windows_subsystem = "windows"]
use std::os::windows::process::CommandExt;
use std::path::Path;
use std::process::Command;
use std::thread;
use std::time::Duration;

fn main() {
    let local_app = std::env::var("LOCALAPPDATA").unwrap_or_default();
    let studio_dir = Path::new(&local_app).join("Leonida").join("Studio");
    let server_py = studio_dir.join("server.py");

    let _ = Command::new("pythonw.exe")
        .arg(&server_py)
        .current_dir(&studio_dir)
        .creation_flags(0x08000000)
        .spawn();

    thread::sleep(Duration::from_millis(700));

    let edge_x86 = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe";
    let edge_x64 = r"C:\Program Files\Microsoft\Edge\Application\msedge.exe";
    let edge = if Path::new(edge_x86).exists() { edge_x86 } else { edge_x64 };

    let _ = Command::new(edge)
        .args(["--app=http://localhost:18492", "--window-size=1060,720"])
        .spawn();
}
