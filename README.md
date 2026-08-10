# ps2mcs

`ps2mcs` is a command-line tool that syncs PlayStation 2 and PlayStation 1 memory card images between an [8BitMods MemCard PRO2](https://8bitmods.com/memcard-pro2-for-ps2-and-ps1-smoke-black/) and a computer, including memory cards used by [PCSX2](https://pcsx2.net/).

Each run syncs the files listed in `targets.json` and then exits. You can run it manually or invoke it from a scheduled task or cron job.

## How syncing works

For each configured memory card, `ps2mcs` compares the modification times of the local and MemCard PRO2 files:

- If the local file does not exist, the remote file is downloaded.
- If one file is newer, it replaces the older file.
- If their modification times match, no transfer is needed.

The MemCard PRO2 file must already exist. The PS2 system clock must also be accurate because `ps2mcs` relies on file modification times to decide which copy is newer.

> [!CAUTION]
> Back up your memory cards before the first sync. Synchronisation can overwrite an older save with a newer one on either device.

## Requirements

Choose one of these ways to run `ps2mcs`:

- Python 3, available from your terminal as `python` on Windows or `python3` on macOS, Linux, and Steam Deck.
- Docker, if you prefer not to install Python dependencies on your computer.

You will also need:

- A MemCard PRO2 with its FTP service configured.
- The MemCard PRO2 FTP username and password.
- The IP address of the MemCard PRO2.
- Network connectivity between the computer and the MemCard PRO2.

## Quick start with Python

### 1. Download ps2mcs

Clone the repository and enter its directory:

```text
git clone https://github.com/craigshaw/ps2mcs.git
cd ps2mcs
```

Alternatively, use GitHub's **Code > Download ZIP** option, extract the archive, and open a terminal in the extracted `ps2mcs` directory. The remaining commands assume that the terminal is in this directory.

### 2. Create a virtual environment and install dependencies

Using a virtual environment keeps the `ps2mcs` packages separate from the rest of your system.

#### Windows

Run these commands in Command Prompt or PowerShell:

```text
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ps2mcs.py --help
```

If Windows does not recognise `python`, try `py -3 -m venv .venv` for the first command instead. The remaining commands stay the same.

#### Linux, macOS and Steam Deck

On Steam Deck, use Konsole in Desktop Mode.

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python ps2mcs.py --help
```

The final command checks that `ps2mcs` and its dependencies can start successfully.

### 3. Add the MemCard PRO2 credentials

Create a file named `.env` alongside `ps2mcs.py`:

```dotenv
MCP2_USER=your-user
MCP2_PWD=your-password
```

Replace `your-user` and `your-password` with the FTP credentials configured on the MemCard PRO2. You can set the same values as environment variables instead if you do not want to use a `.env` file.

### 4. Choose the memory cards to sync

Replace the example entries in `targets.json` with the remote filenames you want to sync:

```json
{
    "targets": [
        "SLUS-21274-1.mc2",
        "SLPM-62703-1.mc2",
        "SLES-03321-1.mcd"
    ]
}
```

Each target must already exist on the MemCard PRO2 and follow the naming convention `<game-id>-<channel>.<extension>`, where the channel is `1` to `8`:

- A PS2 target such as `SLUS-21274-1.mc2` maps to the local file `SLUS-21274-1.bin`.
- A PS1 target such as `SLES-03321-1.mcd` maps to the local file `SLES-03321-1.mcd`.

### 5. Run the first sync

Pass the MemCard PRO2 IP address with `-f` and the local memory card directory with `-l`. Quote paths that contain spaces.

#### Windows

```text
.\.venv\Scripts\python.exe ps2mcs.py -f 192.168.1.111 -l "F:\My Documents\PCSX2\memcards"
```

#### macOS, Linux, and Steam Deck

```bash
./.venv/bin/python ps2mcs.py -f 192.168.1.111 -l "$HOME/PS2/memcards"
```

Replace the example IP address and local path with your own values.

An example successful sync looks like this:

```text
13/10/24 10:26:20:504: [1/2] 06/10/2024 19:53:10 SLUS-21274-1.bin <--> SLUS-21274-1.mc2 13/10/2024 10:25:18 | Remote is newer. Downloading...
███████████████████████████████████████████████████████████████████████████ 100%
13/10/24 10:26:20:522: [2/2] 13/10/2024 10:25:26 SLPM-62703-1.bin <--> SLPM-62703-1.mc2 06/10/2024 19:54:01 | Local is newer. Uploading...
███████████████████████████████████████████████████████████████████████████ 100%
Finished in 0.082s
```

## Command-line options

```text
usage: ps2mcs.py [-h] -f FTP_HOST [-l LOCAL] [-t TARGETS] [-b] [-v]
```

| Option | Description |
| --- | --- |
| `-h`, `--help` | Show the command help and exit. |
| `-f`, `--ftp_host` | MemCard PRO2 FTP hostname or IP address. Required. |
| `-l`, `--local` | Local memory card directory. Defaults to the current directory. |
| `-t`, `--targets` | Targets configuration file. Defaults to `targets.json`. |
| `-b`, `--basic` | Use simpler output without progress bars. |
| `-v`, `--version` | Show the installed `ps2mcs` version and exit. |

Use `-t` when the targets file is not in the current directory:

```text
python ps2mcs.py -f 192.168.1.111 -l "/path/to/memcards" -t "/path/to/targets.json"
```

When using a virtual environment, replace `python` with `.\.venv\Scripts\python.exe` on Windows or `./.venv/bin/python` on macOS, Linux, and Steam Deck.

## Docker

Docker provides an alternative that does not install Python dependencies directly on the host system.

From the `ps2mcs` project directory, build the image:

```text
docker build -t ps2mcs .
```

Create `.env` and configure `targets.json` as described above. Then run the container with both the local memory card directory and `targets.json` mounted into it:

```text
docker run --rm --env-file .env --mount "type=bind,source=ABSOLUTE_PATH_TO_MEMORY_CARDS,target=/memcards" --mount "type=bind,source=ABSOLUTE_PATH_TO_PS2MCS/targets.json,target=/ps2mcs/targets.json,readonly" ps2mcs -f MCP2_IP_ADDRESS -l /memcards
```

Replace `ABSOLUTE_PATH_TO_MEMORY_CARDS`, `ABSOLUTE_PATH_TO_PS2MCS`, and `MCP2_IP_ADDRESS` with the appropriate values for your system. Absolute paths are required for the bind mounts.

For example, on Linux:

```text
docker run --rm --env-file .env --mount "type=bind,source=/home/yourname/PS2/memcards,target=/memcards" --mount "type=bind,source=/home/yourname/ps2mcs/targets.json,target=/ps2mcs/targets.json,readonly" ps2mcs -f 192.168.1.111 -l /memcards
```

On Windows, the equivalent bind-mount paths can use Windows syntax:

```text
docker run --rm --env-file .env --mount "type=bind,source=F:\My Documents\PCSX2\memcards,target=/memcards" --mount "type=bind,source=C:\Users\YourName\ps2mcs\targets.json,target=/ps2mcs/targets.json,readonly" ps2mcs -f 192.168.1.111 -l /memcards
```

## Troubleshooting

### `python` is not recognised on Windows

Try the Windows Python launcher:

```text
py -3 -m venv .venv
```

If neither `python` nor `py` is available, install Python 3 and make it available from your terminal before continuing.

### `No module named aioftp` or `No module named dotenv`

Install the dependencies and run `ps2mcs` with the same virtual-environment interpreter:

```text
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS, Linux, or Steam Deck, use:

```bash
./.venv/bin/python -m pip install -r requirements.txt
```

### MCP2 credentials are missing

Check that `.env` is alongside `ps2mcs.py` and contains both `MCP2_USER` and `MCP2_PWD`, or that both variables are set in the environment where you run the command.

### `targets.json` cannot be found

Run `ps2mcs` from the project directory, or pass the targets file explicitly with `-t`.

### The FTP connection fails

Check the MemCard PRO2 IP address, FTP credentials, FTP configuration, and network connectivity. Confirm that the computer can reach the MemCard PRO2 before retrying.
