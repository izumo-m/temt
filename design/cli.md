# Command line

## Implementation

All client operations are done by the command `temt`, written in Python 3 (3.12 or
later). The command line is read with click and follows click's conventions; this file
records only what temt adds to them. Rationale: the requester's decision, replacing a
hand-written parser of about 1000 lines whose rules users had to learn.

- A bundled app that `deploy` names by app ID comes from the package of the `temt` that
  runs. The `temt` in `.venv` points at the repository, so what is being edited there is
  what gets sent.
- The service command and the `ProxyCommand` call `temt` by name, not by path, so the
  `temt` on PATH at that time runs.
- aws-cli is needed only by `proxy` when it connects through Session Manager.

## Grammar

The form is `temt <target> <verb> [args] [options]`. The target is a noun for the kind
of thing temt handles; the verb is the operation on it. Positional arguments after the
verb name what is operated on (an AMI, instance IDs, an app ID, a port, etc.).

Some commands have a one-word short form, typed as `temt <short form> [args] [options]`.
A short form takes the same arguments and command-line options as the command it stands
for, and behaves the same.

The service is selected with `--svc <svc>`:

- Commands written `--svc <svc>` in the table require it. Those written `[--svc <svc>]`
  (`service list`, `instance list`, `ami list`, `ami prune`, `ami delete`, `app list`)
  may omit it.
- With `--svc`, the service's config file (over the defaults file) decides the
  environment (region and profile; [config.md](config.md#region)), and the command
  deals only with that service's things.
- Without `--svc`, the command deals with the things of all services in the environment
  given by `--profile` and `--region`, else the defaults file and AWS's rules
  ([config.md](config.md#commands-without---svc)).
  Exception: `app list` deals only with the local apps that can be named by app ID, with
  or without `--svc`.
- Commands that do not call AWS (`service list`, `sg list`, `sg add`, `sg remove`, and
  `app list`) take neither `--profile` nor `--region`.

## Commands

| Target | Command | Short form |
| --- | --- | --- |
| `service` | `service apply --svc <svc> [--image-id <AMI ID or name>] [--yes]` | `apply` |
| | `service diff --svc <svc> [--image-id <AMI ID or name>]` | `diff` |
| | `service destroy --svc <svc> [--yes]` | `destroy` |
| | `service list [--svc <svc>] [--format <columns>]` | |
| | `service import --svc <svc> <instance ID> [--yes]` | |
| `instance` | `instance start --svc <svc> [--async]` | `start` |
| | `instance stop --svc <svc> [--async] [--yes]` | `stop` |
| | `instance terminate --svc <svc> [<instance ID>...] [--async] [--yes]` | `terminate` |
| | `instance reboot --svc <svc> [--async] [--yes]` | `reboot` |
| | `instance show --svc <svc> [--apps]` | `status` |
| | `instance list [--svc <svc>] [--format <columns>]` | |
| `ami` | `ami bake --svc <svc> [--yes]` | `bake` |
| | `ami list [--svc <svc>] [--format <columns>]` | |
| | `ami prune [--svc <svc>] [--yes]` | |
| | `ami delete [--svc <svc>] <AMI ID or name> [--force] [--yes]` | |
| `template` | `template show --svc <svc>` | |
| `role` | `role import --svc <svc> <role name or ARN> [--yes]` | |
| | `role delete --svc <svc> [--yes]` | |
| `sg` | `sg list --svc <svc> [--format <columns>]` | |
| | `sg add --svc <svc> <port> [<CIDR>] [--description <description>]` | |
| | `sg remove --svc <svc> <port> [<CIDR>]` | |
| | `sg diff --svc <svc>` | |
| | `sg show --svc <svc>` | |
| `app` | `app list [--svc <svc>] [--format <columns>]` | |
| | `app show --svc <svc> <app ID>` | |
| | `app get --svc <svc> <app ID> <key>` | |
| | `app set --svc <svc> <app ID> <key>=<value>` | |
| | `app unset --svc <svc> <app ID> <key>` | |
| | `app deploy --svc <svc> <app ID or path> [<name>=<value>...] [--reset] [--user <user>] [--bake] [--yes]` | `deploy` |
| | `app remove --svc <svc> <app ID> [--user <user>] [--bake] [--yes]` | |
| `ssh` | `ssh proxy --svc <svc> [<port>] [--user <user>]` | `proxy` |
| | `ssh set-port --svc <svc> <port>... [--yes]` | |

## Parsing

- `--svc`, `--profile`, and `--region` may come right after `temt` or after the command
  (after the verb, or after a short form). The service command puts `--svc` right after
  `temt`; the `ProxyCommand` puts it after the command. Giving one on both sides is a
  usage error. Rejected: also between the target and the verb.
- `--verbose` ([Verbose mode](#verbose-mode)) may come on either side too, and on both:
  it has no value that could disagree.
- Every other option comes after the command, since which options exist depends on the
  verb. Rejected: accepting them right after `temt` too.
- An option repeated after the command takes its last value (click). Exception: `--svc`
  repeated right after `temt` is a usage error, since the service command already puts
  one there; taking the last would act on another service silently.
- `--svc`, `--profile`, `--region`, `--image-id`, and `--format` must not be empty, since
  an empty value would be ignored silently. An empty `--description` clears the
  description.
- The commands that do not call AWS reject `--profile` and `--region`, on either side.
- An option that takes a value takes the next word, even one starting with `-`. Any
  other word starting with `-` is read as an option. The `<key>=<value>` of `app set`
  and the `<name>=<value>` of `deploy` are single positional words that start with the
  name, so the value may start with `-`.
- Usage errors are shown in click's form: the usage line of the command, a hint to its
  `--help`, and an `Error:` line. click words the errors of the command line itself
  (unknown commands and options, missing or extra arguments, ports out of range); temt
  words the checks of values (service names, app IDs, rules, ...). Values from the
  command line appear with unprintable characters replaced by `?`, or escaped by click
  (`'\x1b'`).

## Help and version

- `--help` prints to stdout the help of where it is placed, before reading the other
  arguments of that command:
  - after `temt`: the options of `temt`, each target with its verbs, and the short
    forms;
  - after a target: each verb with every argument and option it takes;
  - after a command or a short form: its usage line and its options.
- Every help ends with a link to docs/usage.md on GitHub and carries no notes on the
  commands; the details are left to docs/usage.md. Options carry no description, except
  `--help` and `--version` (click's). Rationale: the usage that listed every command
  with its arguments and notes was 90 lines, and the options scrolled out of the
  terminal.
- `temt` alone, or a target without a verb, prints that help to stderr and exits with 2
  (click).
- `--version` comes right after `temt` and prints `temt, version <version>` (click's
  form). The version is `version` in the `pyproject.toml` of the installed temt.
- If both `--help` and `--version` are given right after `temt`, the first wins.

## Service command

`apply` writes the service command `~/.local/bin/<name>` if it is missing
([local-files.md](local-files.md#service-command)). `<name> ...` is an alias of
`temt --svc <svc> ...`; since shell completion works on command names, the service's
operations can be typed in this form.

- A command that may omit `--svc` behaves, when called through the service command, as
  if `--svc` were given.
- Giving `--svc` to the service command is a usage error (on both sides of the command).
- `temt` does not look at the name it was called by.
- `proxy` runs as ssh's ProxyCommand; ssh calls `temt` directly, not through the service
  command ([topics/ssh.md](topics/ssh.md)).

## Common behavior

### Profile and region

- `--profile <profile>` uses that profile for this run only, except that a config file
  written by `apply` or `service import` records it
  ([config.md](config.md#profile)). With
  `--svc`, a `--profile` that differs from `AwsProfile` written in the service's config
  file is a usage error, as for the region. It is a usage error for the commands that
  do not call AWS: `service list`, `sg list`, `sg add`, `sg remove`, and `app list`.
- `--region <region>` is accepted by the commands that call AWS, for this run only. No
  command writes it to the config file. With `--svc`, a `--region` that differs from
  `AwsRegion` written in the service's config file is a usage error
  ([config.md](config.md#region)). It is a usage error for the commands that do not
  call AWS, as `--profile` is.
- The region and the account are shown in the confirmations
  ([Confirmation](#confirmation)), not in the other output of commands with `--svc`,
  except where the region is what the message is about: the `ImageId` line of `apply`
  and `diff` that says Ubuntu was chosen ([topics/ami.md](topics/ami.md#selecting)) and
  the errors about the default VPC.

### Messages

- Normal output goes to stdout: progress lines, the displays of `status` and the `show`
  commands, the list of what a command will do before its confirmation, and the stdout
  of `install` and `uninstall` during `deploy` and `app remove` (their stderr and ssh's
  go to stderr as they are).
- Warnings, errors, the usage after a usage error, and the `[y/N]` prompt go to stderr,
  so that they stay on screen when stdout goes to a file or a pipe.
- Also on stderr, so that stdout holds only the data: the environment line of the
  commands without `--svc` ([List tables](#list-tables)), and every message of `diff`
  and `sg diff`, the report that there are no differences included (empty stdout means
  no differences).
- Lines that belong to a warning or an error go to stderr with it: the instances found
  before a too-many or unknown-ID error, the state `bake` leaves before its error, and
  the newline that closes `^C` on an interrupt.
- If stdout is closed at start (`>&-`), messages that would go to stdout go to stderr,
  and data for other programs (tables, `app get`, diff changes, `--help`, `--version`)
  is dropped silently, since nobody reads it. If stderr is closed at start (`2>&-`),
  what would go there is dropped; the exit code is unchanged.
- The stdout of `install` and `uninstall` passes through temt, so a reader that closes
  early (`| head`) does not cut them off: the rest is dropped and they run to the end.
- Everything `proxy` writes goes to stderr, because as the ProxyCommand its stdout is
  the ssh channel.
- The order of stdout and stderr holds on a terminal, and progress shows at once
  through a pipe. Characters the
  locale cannot encode are written as backslash escapes. If the reader of stdout or
  stderr closes early (`| head`, `2>&1 | head`), the rest of that stream is dropped
  silently and the command goes on. The stderr of ssh, and of `install` and `uninstall`
  through it, is not read by temt, so such a reader may still cut ssh off.
- Progress lines carry the time; warnings, the findings of IAM Access Analyzer listed
  before an error, and the lines of verbose mode carry the program name
  (`temt: warning:`, `temt:`). An error that ends
  the command is an `Error:` line (click's form).
- A path under the home directory is shown starting with `~/`
  (`~/.config/temt/<svc>.toml`), in every message, errors from the OS included (the
  requester: shorter, and the same as the ssh side; a shell expands it when pasted).
  Rejected: the path from `/`. An app directory given as an argument that does not
  exist is shown as given.
- Wording is English, ASCII only.
- Exception: text that is not temt's own wording is shown as is, Japanese included:
  values from the user's side (config file, ssh config, environment variables,
  arguments, `manifest.toml` values, file names and paths, profile names) and text
  returned by AWS or external commands (botocore exception text, etc.).
  - In these, unprintable characters (control characters, characters that change text
    direction, whitespace other than the ASCII space, etc.) are replaced by `?`, in
    errors, warnings, and progress lines alike.
  - A multi-line AWS error text is joined into one line with `; ` (after a line ending in
    `:`, with a space).
  - Not replaced: values that follow rules set by temt or AWS (AWS IDs, AMI names,
    states, names that passed a rule), and fixed text from the OS (the reason of a file
    error, etc.).
  - Exception: the version, defaults, and descriptions in `manifest.toml`, and app
    option values. In messages and in
    `app show`, only the unprintable characters that disturb the terminal are replaced
    ([commands/app.md](commands/app.md#app-options)). In a list table, all unprintable
    characters are replaced, as for other values ([List tables](#list-tables)).
- Data for other programs goes to stdout in UTF-8 regardless of the locale: list tables
  ([List tables](#list-tables)), the value of `app get`
  ([commands/app.md](commands/app.md#app-get)), and the changes of `diff`
  ([commands/service.md](commands/service.md#diff)) and of `sg diff`
  ([commands/sg.md](commands/sg.md#sg-diff)). The help of `--help` and the version of
  `--version` are ASCII.

### Verbose mode

- Verbose mode is on with `--verbose`, or with the environment variable `TEMT_VERBOSE`
  set to a non-empty value. temt then reports, one line each on stderr, every AWS API
  it calls and every external command it runs (`ssh`, `ssh-keygen`, and the `aws` that
  `proxy` becomes), just before doing so.
- An API line is `temt: aws: <service> <operation>` in aws-cli's names, followed by the
  parameters as one line of JSON (nothing when there are none). Responses are not
  shown. Every call is reported, those of paging and of the SDK's waiters included.
- Calls the SDK makes on its own to obtain credentials (for a profile that assumes a
  role or uses SSO) are not reported: their parameters carry tokens.
- A command line is `temt: run: <command line>`, with each argument quoted as for a
  shell. It is one line, so a newline inside an argument (the scripts `deploy` runs on
  the instance) shows as `?`.
- The lines go to stderr, so stdout is the same with and without the mode (tables,
  `diff`). Values are shown as they are (JSON writes a newline as `\n`), with
  unprintable characters replaced by `?` as in other messages. Nothing is masked: what
  the config file holds (user data, policies) and app values appear, as they do in
  `diff` and `app show`.
- Every command accepts `--verbose`, the ones that do not call AWS included; they have
  nothing to report.
- `--verbose` sets `TEMT_VERBOSE` for the run, so the ssh that `deploy` and
  `app remove` run, and the `proxy` under it, report too. ssh passes its environment
  to the ProxyCommand, so `TEMT_VERBOSE=1 ssh <name>` shows what `proxy` does; an
  option cannot reach `proxy` there.
- Decided by the requester: the parameters are included, since the names alone do not
  show what was filtered or passed; both the option and the variable exist. Rejected:
  names only; the botocore debug log (hundreds of lines for one command); the option
  alone (it does not reach `proxy` when the user runs ssh); the variable alone.

### Bytes that cannot be read

Bytes that the locale's encoding cannot decode (in arguments, environment variables and
file names) are treated the same way everywhere:

- Shown (messages, tables, `app get`): replaced by `?`, like other unprintable
  characters, in the paths of errors from the OS too.
- Output of an external command that temt reads (`ssh-keygen`, `ssh -G`): decoded as
  file names are, and shown with `?`.
- Files temt reads (config files, `manifest.toml`, the ssh config): must be UTF-8;
  otherwise the command stops naming the file. From the `.pub` that `proxy` sends, only
  the key type and body go to AWS; the comment, which may hold such bytes, is not sent.
- Values that would be written to a file or sent to AWS stop the command where they are
  read, before anything changes: `TEMT_CONF_DIR` and `TEMT_SSH_DIR` (no unprintable
  characters), the AMI id or name of `ami delete` (valid UTF-8), and the `app set` value
  and app options (valid UTF-8). Names checked by a rule (services, apps, instance IDs)
  never hold them.
  A file path given as an argument may hold them.
- A `[y/N]` answer that cannot be read is not `y`.
- temt expects a UTF-8 locale (C included, which temt reads as UTF-8). Under a locale
  with another encoding, it does not crash, but text it writes to files is UTF-8.

### Exit codes

- The exit code tells what runs next (`&&`, a script) whether what was asked for is
  done. It does not tell whether something abnormal happened.
  - 0: done. This includes the cases where it was already so or there was nothing to do
    (`stop` with no instance, `apply` with no differences, `ami prune` with nothing to
    delete), and a command that only shows, when it showed everything (`diff`, whether or
    not there are differences).
  - 1: not done, whatever the reason: a failure; part of it left undone (`service list`
    that skipped files, `ami prune` that kept an AMI it was deleting); a target named on
    the command line that does not exist (`terminate <instance ID>`, `sg remove`); a
    confirmation answered other than `y`; Ctrl-C.
  - 2: a usage error (click's code).
- A declined confirmation is 1 because the command asked for (`bake`, ...) was not
  carried out: in `bake && terminate --yes`, answering `N` to `bake` must not go on to
  terminate the unbaked instance. Rejected: 0 on the ground that declining is the user's
  choice and nothing abnormal; `grep` finding nothing is 1 as well. In `ami prune`, what
  is asked for is to delete the AMIs the user approves, so declining an AMI, or all of
  them, is 0 ([commands/ami.md](commands/ami.md#ami-prune)).
- A usage error found while running (an unknown column in `--format`, a `--region` that
  differs from `AwsRegion`, ...) is shown like those of the command line, with the usage
  line of the running command ([Parsing](#parsing)).
- Interrupted by Ctrl-C: click closes the `^C` line, prints `Aborted!`, and exits with 1.

### External commands

Before running, a command checks that the external commands it uses exist; if one is
missing, it exits naming it.

- `ssh-keygen`: `apply` and `diff`, only when the default login key must be created.
- `proxy`: `ssh` (for `ssh -G`), and `aws` and `session-manager-plugin` when
  `TEMT_LOGIN` is `ssm`.
- `ssh`: `deploy` and `app remove`.

If the AWS SDK for Python (boto3) is not installed, every command exits saying so,
except those that do not call AWS (`service list`, `sg list`, `sg add`, `sg remove`, and
`app list`).

### Deadlines

Waiting for AWS or the instance to reach a state is done in stages, each with a deadline
([topics/instance.md](topics/instance.md#waiting)), except `bake` (and `deploy` and
`app remove` with `--bake`, `set-port`, and `service import`) waiting for the AMI. When
a deadline passes, the command exits saying which stage did not finish. Each stage
reached is reported once.

Other waits have no deadline of temt's own: `apply` waiting for the lock of the ssh
config (held only while one file is rewritten), the ssh sessions of `deploy` and
`app remove` (while `install` or `uninstall` runs), and name resolution in the global
IP address lookup. `apply`'s wait for a new instance profile has the limit of the AWS SDK,
and its failure is shown as the SDK's error.

### Missing config file

- A command run with `--svc` other than `apply`, `destroy`, `service import`, and
  `app list` exits, prompting to run `apply`, if the config file is missing.
- `apply` asks whether to create the service and writes the scaffold
  ([commands/service.md](commands/service.md#scaffold)).
- `service import` requires the config file to be missing: it imports only into a
  service that has none, and with one it exits doing nothing
  ([commands/service.md](commands/service.md#service-import)).
- `destroy` exits saying only that the config file is missing; it does not prompt
  `apply`, since it would delete what `apply` makes. A mistyped service name stops
  there. To clean up a service whose config file was deleted, the user creates an empty
  one and runs `destroy`.

### Not applied

- Commands that assume `apply` has been run (`start`, `bake`, `template show`,
  `set-port`, and the `app` commands with `--svc` other than `app list`) look for the
  launch template before
  their first operation on AWS, and if it is missing, exit prompting to run `apply`.
  `start` checks the template also when it resumes a stopped instance.
- These do not check: `apply`, `diff`, `destroy`, `stop`, `terminate`, `reboot`,
  `status`, `instance list`, `service import`, `ami list`, `ami prune`, `ami delete`,
  `role import`, `role delete`, `sg diff`, `sg show`, `proxy`.
  - `status` does not stop; it shows that the service is not applied.
  - `sg show` shows that the next `apply` will create the security group if it is
    missing.
  - `diff` shows missing resources as to be created; `sg diff` shows every rule as to be
    added.

### `--async`

- `start`, `stop`, `terminate`, and `reboot` wait for completion by default. With
  `--async` they wait only until AWS accepts the request (`run-instances`,
  `start-instances`, `stop-instances`, `terminate-instances`, `reboot-instances`).
- Completion is:
  - `start`: the instance can be logged into (the SSM agent reports `Online` after the
    launch); with `WaitForSsm = false`, the instance is `running`
    ([commands/instance.md](commands/instance.md#start)).
  - `stop`: the instance is `stopped`.
  - `terminate`: the instance is `terminated`.
  - `reboot`: the instance has rebooted and can be logged into again (the boot_id is
    read as changed).
- `terminate` cleans up known_hosts even with `--async`.
- `bake` and `destroy` always wait for completion.

### Stale reads

- `describe-instances` lags the request by a few seconds, so a command run right after
  an `--async` request may see the old state. The user confirms with `status` that the
  state has settled before the next operation. The behavior of a state-changing command
  (`apply`, `bake`, `deploy`, etc.) run without that check is not guaranteed.
- `start`, `stop`, `reboot`, and `terminate` are built so that, even if they misread a
  stale state, running them again converges.
- `start` right after `start --async` can launch a second instance. This is made visible
  by a warning in `status`, and is cleaned up by `terminate` with the instance ID.

### Intermediate states

`start`, `stop`, and `reboot` (with `--async`) send their request to AWS even for an
instance in an intermediate state, and let AWS refuse, except where no request is needed
(`start` on `pending`, `stop` on `stopping`). An instance that is shutting down counts
as absent for most commands. The rules are in
[topics/instance.md](topics/instance.md#intermediate-states).

### Confirmation

- Before changing anything, these list the targets and ask for confirmation with
  `[y/N]`: `apply`, `stop`, `terminate`, `reboot`, `bake`, `destroy`, `service import`,
  `ami prune`, `ami delete`, `role import`, `role delete`, `set-port`, and `deploy` and
  `app remove` with `--bake`.
- `ami prune` asks once for each AMI to delete instead of once for all
  ([commands/ami.md](commands/ami.md#ami-prune)); an answer other than `y` skips only
  that AMI and does not end the command.
- `apply` ends without asking if there are no differences. For a new service it also
  asks first whether to create it ([commands/service.md](commands/service.md#apply)).
- The confirmations of these commands with `--svc` name the region and the account the
  command acts in, so a run against an unintended region or account (a forgotten
  `--profile`, ...) is noticed there: `apply` (the question whether to create the
  service included), `destroy`, `stop`, `terminate`, `reboot`, `bake`, `set-port`,
  `deploy --bake`, `app remove --bake`, `service import`, `role delete`, `ami prune`,
  and `ami delete`. The account is looked up for this, one more AWS call; with `--yes` nothing is asked, so it
  is not looked up. `ami prune`
  and `ami delete` without `--svc` already show the environment line
  ([List tables](#list-tables)). `role import` rewrites only the local config file, so
  its confirmation names neither. The other commands with `--svc` do not show the
  region (the requester: in a destructive operation's confirmation, knowing which
  region's resources are affected is enough).
- The list of targets goes to stdout and the prompt to stderr; `stop`, `terminate`, and
  `reboot` print no separate list and name their targets (instance IDs and states) in
  the prompt itself. The answer is read from stdin. Except in `ami prune` (above), any
  answer other than `y` or `Y` ends with exit code 1 without doing anything
  ([Exit codes](#exit-codes)). Declining is the user's choice, so it is reported as
  cancelled, not as an error.
- `--yes` skips the confirmation. If stdin is not a terminal and `--yes` is not given,
  the command exits saying `--yes` is needed.

### Locks

`start`, `stop`, `terminate`, `reboot`, `bake`, `destroy`, `service import`, `set-port`,
`deploy`, and `app remove` take the per-service lock before acting. `ami prune` takes
the lock of an AMI's service each time it deletes one AMI
([topics/instance.md](topics/instance.md#locks)).

## List tables

`service list`, `instance list`, `ami list`, `app list`, and `sg list` follow docker:

- The first line is the column names (the header); from the second line on, one item per
  line.
- Columns are aligned with spaces; the last column is not padded.
- A header is one uppercase English word without spaces.
- A missing value is shown as `-`. With no items, only the header is printed.
- Unprintable characters, such as newlines and tabs, are replaced by `?`.
- The table is written to stdout in UTF-8, while the environment line and warnings go to
  stderr, so the table alone can be piped to `grep` or `awk`.
- If the reader closes early (`| head`, etc.), the command stops writing silently.
- They only display; they take no lock.

Values:

- Values temt builds contain no spaces, except times.
- A time is the local time to the second in the form `2026-09-20 12:00:00`. Times shown
  outside tables use the same form, except the time stamp at the head of a progress
  line, which is `12:00:00`.
- Launch template versions are written `<template name>:<version>`, joined by `,` when
  there are several (`temt-web-template:3,mine:1`). A template name can contain neither
  `:` nor `,`, so the separators cannot be mistaken.
- Values from AWS or the config file (AMI names, tag values, `ImageId`, etc.) are printed
  as written, so they may contain spaces. When splitting columns with `awk`, expect a
  time column to split into date and time, or put time columns and such columns last
  with `--format`.

`--format <column>[,<column>...]` selects the columns and their order.

- Columns are named by their header, case-insensitively. An unknown, repeated, or empty
  name is a usage error that lists the available names.
- Some columns are output by default; others only when chosen with `--format`.
- Column names are checked before calling AWS. AWS is not called for columns that are
  not chosen.
