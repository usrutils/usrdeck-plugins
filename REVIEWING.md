<!--
SPDX-FileCopyrightText: 2026 usrutils
SPDX-License-Identifier: MIT
-->

# For reviewers

The checks find known signs. They cannot prove that a plugin is harmless, and somebody who wants to hide something can get around them. So a green check only means that you can start to read.

## The marks

| Mark | What was done |
|---|---|
| **Listed** | The checks have no errors, and a person went through the [first list](#before-a-merge) |
| **Reviewed at this version** | A person has also read [every file](#for-the-mark-reviewed) of exactly this version |
| **Approved by usrutils** | The owner approved exactly this version, and it was [tried](#for-the-mark-approved). Nobody needs to have read every file for it, so it does not replace a review |

None of them is a promise, so do not promise anything about a plugin in our name.

## Before a merge

Open the summary of the check first. Everything marked **Look** needs a person.

- [ ] **Does the pull request change only its own folder?** If it also touches `.github/` or `tools/`, its check results mean nothing, because it could have changed the checks. Close it and ask for two pull requests.
- [ ] **Who sends it?** Same account as before? A new account, or a name that is almost like a known one, is a reason to read more. GitHub names can be given up and taken by somebody else, so look at the age of the account when an old plugin gets an update after a long time.
- [ ] **What does it want?** Is every permission and server needed for what the description says? `commands` and `profiles` give away the whole account of the user.
- [ ] **What do the changes do?** Read the diff on the page **Files changed**, including pictures and data files.
- [ ] **Does it load or decode something?** Then find out what, or say no.
- [ ] **License of the code:** approved by the OSI, the text is in the folder, and it fits.
- [ ] **License of the artwork:** named, with credit, and the source really says the same.
- [ ] **Names and pictures:** no logos or covers of others, nothing that looks official.
- [ ] **Allowed at all?** Go through [what is not allowed](CONTRIBUTING.md#what-is-not-allowed).
- [ ] **The boxes are ticked**, and every commit is signed off.

If you do not understand a part, ask the author. "I cannot read this" is a good enough reason to say no.

Never start a submitted plugin on your own computer before you have read it. For a first try use a virtual machine, or a user account without your files.

### Links to compiled plugins

- [ ] The repository belongs to the author, and the commit is on one of its own branches. GitHub also shows commits of forks under the address of the original.
- [ ] The check could download the file, and the checksum fits.
- [ ] Run the workflow **VirusTotal** with the number of the pull request, if the key for it is set. It only asks for the checksum and uploads nothing.
- [ ] The mark stays **Listed**, unless you have built the file yourself and got the same one.

### Plugins that are a part of usrdeck

- [ ] The source and the page in the guide open without signing in.
- [ ] Servers, accounts and programs in the entry are what the code at this commit uses.
- [ ] When a new version of usrdeck changes one of these, the entry gets the new commit and version.

### Plugins from the form

1. Check that all boxes in the issue are ticked.
2. Unpack an attached archive in an empty folder, and read before you do anything else.
3. Make a branch with `plugins/ID/`, with the GitHub name of the author in `author`.
4. Write the address of the issue into the commit message and the pull request, because the author agreed to the terms there. The check wants this link.

## Merge it

With an account that is an admin of this repository, a signed in [gh](https://cli.github.com) and the newest `main`:

```sh
git pull
python3 tools/merge.py NUMBER
```

It wants a green `Result` for the newest commit, goes through our rules once more, and shows what is in the pull request and what a person has to look at. After your yes it merges exactly this commit and saves `PLUGINS.md`, `REMOVED.md` and `index.json` on `main`, signed off with the name and address that your git has. Nothing from the pull request is started.

No workflow can write to `main`, so this has to be a person. If saving did not work, `python3 tools/merge.py --list` does only that part. Use it too after a merge on the website, or when the workflow **Catalogue** is red.

## After the merge

- [ ] The [catalogue](PLUGINS.md) shows the entry, and the workflow **Catalogue** is green. usrdeck reads `index.json`, where GitHub can need five minutes to show the new one.
- [ ] The pull request has the label `state: approved`. The workflow **After a merge** sets it.
- [ ] If it came from an issue: change `state: needs review` to `state: approved` there by hand, say thank you with a link to the entry, and close it.

## For the mark reviewed

Read every file, all lines. Then get the checksum:

```sh
python3 tools/catalogue.py --digest ID
```

Add an entry to [reviews.toml](reviews.toml) in a pull request of its own. `looked_at` says what you have read. The mark counts for exactly these files, so it goes away with the next change.

## For the mark approved

Only the owner gives this one. It says two things: the owner wants this version in the collection, and somebody has really tried it on each of the systems in `tested`. Wine is not Windows, and "it should work" is not a test. Try at least:

- [ ] a key, a small and a large widget on the touch strip
- [ ] every setting, no settings at all, and values that make no sense
- [ ] everything it does with presses, turns and taps, and for other widgets
- [ ] that it works again after a restart of usrdeck

Then add an `[[approvals]]` entry to [reviews.toml](reviews.toml), with the checksum from `--digest` as above. Like the other mark, it is gone after the next change of the files. Both can stand at the same version.

## An error that is fine

Sometimes a rule is wrong about a file. Do not weaken the rule for everybody. Add an `[[exceptions]]` entry to `reviews.toml` with the checksum of this one file (`sha256sum FILE`) and the reason. The finding is still shown, but does not stop the merge.

## Priorities

1. Harmful plugins
2. Security updates
3. Broken plugins
4. Updates
5. New plugins

## Something harmful

1. Take it out first: delete `plugins/ID/` and add an entry to [removed.toml](removed.toml) with what it did and what people should do. `REMOVED.md` is made from it. The id cannot be used again.
2. Look for other entries of the same author.
3. Answer the person who reported it, in the private report.
4. Ask yourself whether a check could have found it, and add a rule with a test.
5. If people could have lost data, write it where they will see it, such as the release notes of usrdeck.

If you are not sure yet, put a warning into the catalogue. It goes into [problems.toml](problems.toml), and people see the text in usrdeck:

```sh
python3 tools/merge.py --problem ID --text "One short sentence"
```

## Questions about rights

Hide the entry while you look at it, if the claim sounds plausible. This in `problems.toml` takes it out of the catalogue:

```toml
[[problems]]
id = "moon"
hide = true
```

The files are still in `plugins/`, so delete the folder too if they should not be public at all. Tell the author in the issue and let them answer. When it is clear, take the lines out again or remove the plugin with an entry in `removed.toml`.

## What goes into the public files

`removed.toml` and `problems.toml` have no names of people, and no details that help to use a hole.

## The weekly scan

Every week, all scans run again over the whole collection, because their rules and signatures get better. If one finds something, an issue with the highest priority is opened. It names the command that puts a warning at these entries, because the scan itself cannot change the catalogue. Look at the run and decide. When it is solved, delete the warning from `problems.toml` in a pull request.
