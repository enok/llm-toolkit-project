---
title: Multi-account git identity isolation
tags: [git-conventions, identity, ssh, includeif, multi-account]
---

# Multi-account git identity isolation

Detail for the Known pitfalls in `SKILL.md`: one machine with several accounts on the same hosting service, where the keys, the SSH client and the commit identity each have to follow the account that owns the repository.

## One key per account

- Generate a separate SSH key per account and upload each public key to its own account. Account-level keys on GitHub and GitLab are refused on a second account, so one key cannot stand for two of them; per-repository deploy keys and some self-hosted services differ, so do not rely on the refusal as a safeguard.
- `IdentitiesOnly yes` under `Host *` makes ssh offer only the keys named by `IdentityFile` (plus the default `~/.ssh/id_*` files) instead of whatever the agent holds first. It is only safe when every host entry also names its key: with no `IdentityFile`, ssh offers nothing useful and the connection fails or falls to the wrong default key.
- Give each account a `Host <alias>` block that carries the real `HostName`, `User git` and that account's own `IdentityFile`, and clone through the alias (`git clone git@<alias>:<owner>/<repo>.git`). The alias is what makes the first clone work, before its directory exists and while no directory-based rule can match. The account that uses the plain `<host>` name needs its own `Host <host>` block with its key too.

```sshconfig
Host <alias>
  HostName <host>
  User git
  IdentityFile <path>/<key-account-b>

Host <host>
  User git
  IdentityFile <path>/<key-account-a>

Host *
  IdentitiesOnly yes
```

- ssh uses the first value it finds for most options but collects every `IdentityFile`, so keep `IdentityFile` out of `Host *` and put the specific blocks above it. Check what ssh will really use with `ssh -G <alias>` (look at the `hostname` and `identityfile` lines).

## Select the identity per repository

A leftover global identity defeats the guard below: `useConfigOnly = true`
refuses a commit only when no `user.name` and `user.email` is in effect, and
a global or system value still applies, and nothing reports it. Check for one first. Run
`git config --show-origin --get-all user.email` (and `user.name`) from a
directory outside every account scope; it should print nothing.

Who does what:

- An agent may run the diagnosis, which only reads, and report the output:
  each value with the file it comes from, so the owner sees where it is set.
- An agent must not unset, edit or move a global or system value on its own.
  That file is the owner's, and the old value would be lost with no record.
- If a value prints, report it and ask the owner. Preferably the owner makes
  the change, for example `git config --global --unset-all user.email` (same
  for `user.name`), or by editing the file named in the output, after
  checking that no other setup depends on it. If the owner asks the agent to
  do it, first write the old values into the report, then change only what
  the owner approved.
- A value that comes from the system config, or from a file the agent does
  not own, is never the agent's to change.

In the global git config, which is the setup the owner has asked for and not a pre-existing value, set the strict default and include one account config per scope. Include order matters: a later `includeIf` overrides an earlier one, so the specific rule goes last, and two overlapping rules naming different accounts resolve silently to the last.

```gitconfig
[user]
  useConfigOnly = true

[includeIf "gitdir:<path-account-a>/"]
  path = <path>/<account-a>.gitconfig

[includeIf "hasconfig:remote.*.url:git@<host-or-alias>:**"]
  path = <path>/<account-b>.gitconfig
```

Each account config file holds that account's identity, and the signing key when the account signs commits:

```gitconfig
[user]
  name = <account-name>
  email = <account-email>
  signingkey = <key>
```

- `gitdir:` selects by working directory; the trailing slash is what makes it cover every subdirectory, so keep it.
- `hasconfig:remote.*.url:` selects by remote URL and needs git 2.36 or newer. Use it when the accounts' repositories are not separated by directory, and write the pattern against what the remote URL actually holds, which is the alias whenever the repository was cloned through one. It matches the raw `remote.*.url` value only: `ssh://` and https URLs need their own pattern, `insteadOf` rewrites and `pushurl` are not seen.
- When git refuses with `fatal: no email was given and auto-detection is disabled`, the guard worked: no scope rule matched. Stop, work out which account owns the repository, and add or correct the scope rule. Never set a global `user.email` (or a guessed local one) to get past it, and do not rewrite or force-push commits already pushed without the owner's approval.
- Where the SSH alias is not used, override the key inside the scope that includes it: `core.sshCommand = ssh -i <key> -o IdentitiesOnly=yes`.

## Verify before the first commit

- `ssh -T git@<alias>` (and `git@<host>`) exercises the ssh config route and, on services that greet by account name, shows which account the key authenticates as. It does not exercise `core.sshCommand`.
- `git ls-remote origin`, run inside the repository, goes through whichever route git will really use, `core.sshCommand` included. It proves access to that repository, not which account answered.
- `git var GIT_AUTHOR_IDENT`, run inside the repository, reports the identity the next commit will carry, including `GIT_AUTHOR_NAME` and `GIT_AUTHOR_EMAIL` from the environment, which `git config user.email` misses. With no identity in effect it fails with the refusal above; treat that as a failure to fix, not a pass.
- `git config --show-origin --get-all user.email` shows which file supplied the value, so a rule that did not match, or a global leftover, is visible. Run all of these in each fresh clone before committing.
