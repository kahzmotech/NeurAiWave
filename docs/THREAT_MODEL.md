# Security and privacy model

The technical version. For a short one in plain words, see [your privacy](PRIVACY.md).

## Protected

| Threat | Protection |
|---|---|
| Data sent over the internet | Seccomp filter in every process, inherited by the LLM: only local (`AF_UNIX`) sockets can be created. `io_uring`, which could sidestep the filter, is blocked too. |
| Laptop or disk stolen | Records are AES-256-GCM encrypted. The key is sealed by `systemd-creds` to this computer (with its TPM, if it has one) and your user account. Where that is not possible, your passphrase protects it. |
| Data copied to another computer | A sealed key does not open there. Without sealing, the copy is only as safe as your passphrase. |
| Typed text leaking | Text is never collected. Key codes never leave the capture service. |
| Another user on the computer | The capture service checks the caller's user ID with the kernel, and sends nothing while another user's session is active. |
| Records altered or swapped | Each record is authenticated and bound to its position. Altered records are rejected and counted. |
| A backup file copied by someone | AES-256-GCM with a key made from your passphrase (scrypt, 10 characters or more). Altered files are refused. |
| A fake or damaged model file | The file's SHA-256 must match the pinned value. |

## Not protected

- **Malware already running as you, or anyone with root.** Such a program can ask
  for the key as you can. A passphrase narrows this to when the app is unlocked.
- **Deleted records.** Someone with your files can delete records or restore an
  old copy. The app cannot tell.
- **Key timing is not nothing.** Only one program at a time can read the timing stream, so
  nothing can listen along with the agent. But while the agent is stopped or paused, another
  program of yours could take its place, and timing can leak hints about text. Only summaries of about 90
  seconds are stored, which removes that detail.
- **Lost key.** A cleared TPM, a reinstalled system, or a forgotten passphrase
  means the data is gone unless you saved a backup. There is no back door.
- **Weak backup passphrases.** A backup opens on any computer, so a thief can
  guess at leisure. Use several random words.
- **Exported reports and study files** are ordinary readable files. Study files are
  de-identified, but work hours and answers could still point to someone.
- **The desktop pet is visible to people near you** and in shared screens. It shows whether you are typing and how
  many keys today, and asks if you are OK after a sudden change. It never shows results. You can turn it off.
- **Sitting times** are stored. Once a minute the app asks GNOME how long ago any
  input happened. It never learns what was pressed, clicked or opened.
- **Other programs as messengers.** The lock covers NeurAiWave's own processes.
  Code could in theory ask another program on your desktop to connect for it.
  NeurAiWave does not, and the source is open so you can check.

## Without systemd

The keyboard service starts as root to create its folder, then gives up root for good and
continues as the user `neuraiwave` with only the `input` group. The network lock is the same.
**Missing:** systemd's sandbox, which also hides your files and limits system calls. So a
flaw in this service could do more there. It still sends timings only to your user.

## Systems that cannot seal a key

With systemd older than 256, or none, the key cannot be tied to the computer. The app then
**requires** a passphrase (scrypt, 10 characters or more) and does not let you remove it. A thief
with your files can guess at leisure, so use several random words.

## Without a TPM

`systemd-creds` falls back to a key on the disk readable only by root. That still
stops a copied folder, but not someone who takes the whole disk. Use full-disk
encryption or a passphrase. The Privacy page says which protection is active.
