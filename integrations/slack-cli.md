# Slack CLI

Install the official [Slack CLI](https://github.com/slackapi/slack-cli) from a pinned release
asset, not the pipe-to-shell installer.

## Secure installation

- Pin an exact release tag; never `latest` (it changes under you and cannot be re-verified).
- Verify the published SHA-256 before extracting.
- Refuse to overwrite an existing `slack` executable: stop and ask the user (it may be another
  tool or a version they rely on).

```bash
{ command -v slack || [ -e "$HOME/.local/bin/slack" ]; } && { echo "slack already installed; not overwriting"; exit 1; }
SLACK_CLI_VERSION="<pinned-version>"; SLACK_CLI_SHA256="<published-digest>"
ASSET="slack_cli_${SLACK_CLI_VERSION}_linux_64-bit.tar.gz"
curl -fsSL --proto '=https' -o "$ASSET" "https://downloads.slack-edge.com/slack-cli/${ASSET}"
echo "${SLACK_CLI_SHA256}  ${ASSET}" | sha256sum --check --status || exit 1
mkdir -p "$HOME/.local/opt/slack-cli" && tar -xzf "$ASSET" -C "$HOME/.local/opt/slack-cli"
```

Never automate `slack login` or pass tokens on the command line.

## Long messages

A message near 12,000 characters is refused with `msg_too_long` (observed through the Slack connector: about 11,500 characters were accepted, about 12,100 refused). Check the length before sending instead of finding the limit by a failed call. When a recurring mirror, such as a status table, grows with every row, split it before it reaches about 11,000 characters: send the parts as replies in the same thread, repeat the table's header rows in every part, and label them "part 1 of 2", "part 2 of 2", so the thread still carries the whole table.

## Slack message without the "Sent using" footer: save a draft

A message sent through a Slack connector can carry a footer that names the assistant. When the person wants the post to read as their own, save it as a draft with the connector's draft tool, give them the link, and let them press Send.

## Slack draft error `attached_draft_exists`

- The connector keeps one attached draft per channel. While one is waiting there, saving another fails with `attached_draft_exists`.
- The connector cannot read a draft back. If a retry returns this error, do not report the new text as saved: the draft in Slack may still be an older one.
- Give every instruction that saves a draft a fallback for this error: show the full text to the person, say that an older draft is in the way, and ask them to send or delete it first.
- An unattended run that saves a draft must also tell the person it is waiting (`skills/assistant-workspace-cleanup/references/scheduled-task-lessons.md` › Draft instead of send: notify the person).
