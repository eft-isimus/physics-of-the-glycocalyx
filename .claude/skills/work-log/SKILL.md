---
name: work-log
description: Write a very short log entry of what was done in this chat, or look back through the log to recap or answer a question.
disable-model-invocation: true
argument-hint: "[what to log, or a question about past days]"
---

# Work log

The log is `C:\Users\ayush\Documents\GitHub\physics-of-the-glycocalyx\work_log.md`. Always use this full path, so every chat uses the same file. It isn't in git.

The user's request: $ARGUMENTS

- Nothing given, or something to log → **Write an entry**.
- A question, a check or a recap → **Look back**. Don't write anything.

Log only when the user calls this skill.

## Write an entry
1. **Read the chat.** Today by default, or the period the user gives. Cover this chat only.
   ```bash
   python .claude/skills/work-log/read_chat.py --since 2026-12-23 --until 2026-12-23
   ```
   Don't rely on memory, because long chats get summarised. If the output is too long to read at once, read it in parts.
2. **Follow any directions the user gave** about what to include. Then still go through all the messages for something important they didn't mention, and add it.
3. **Pick what matters**, using the lists below. Include every message marked `(reminder!)`.
4. **Check the facts** you can check quickly, such as whether a run was really submitted or a change committed. Log what happened, not what was only discussed.
5. **Read the top of the log** (Open items and the days you are writing) just before editing, since another chat may have changed it. If the day already has an entry, add to it and merge repeats. Don't change other days.
6. **Update Open items:** add new ones, and remove those that are done.
7. **Show the user** the entry as written, and any open items added or removed. If you added something they hadn't mentioned, say so.

### Include
- Changes to the main scripts or a workflow, and why.
- New simulations: what, why, and when they may finish. Estimate from `progress.txt` or similar earlier runs, and write "est."
- Simulations that finished and are waiting to be analysed.
- Conclusions from analysis, with the key numbers and run time.
- Decisions and definitions, and why.
- Runs that failed or were cancelled, and things that didn't work.
- Problems found but not fixed.
- Next steps the user mentioned but didn't start.
- Changes to the Claude workflow: skills, CLAUDE.md, or a new kind of task for Claude.
- Reminders.

Say where to find something (run folder, notebook section) in a few words when it helps.

### Leave out
Plot tweaks, general questions, routine commits and downloads, step-by-step details, and personal details or passwords.

### Length
A few sentences per day in total, even if several chats add to it. Use short bullets with a bold topic, and skip topics with nothing to say. If it gets longer, keep what the user would need weeks later.

## Look back
1. The newest day is at the top. Read Open items and only the days needed, or search the file for a topic (`grep -n -i "stacked" work_log.md`). Don't read the whole file for a recent question.
2. Answer from the log, with dates.
3. The log shows how things were on that day. If the answer depends on something that may have changed, such as whether a run has finished, check it now (`run-sims` has the commands).
4. If the log doesn't have the answer, say so. Not being in the log doesn't mean it wasn't done, since only some chats are logged. Offer to check git, the server or the notebook.
5. In a recap, mention open reminders.

## Format
If the file doesn't exist, create it with this layout. Leave out Open items headings that have nothing under them.
```markdown
# Work log

## Open items
**Reminders**
- (reminder!) What to do. [2026-12-23]

**Simulations running**
- Run folder: what for, est. finish date. [2026-12-23]

**To analyse**
- Run folder. [2026-12-23]

**Problems not fixed**
- What, and where. [2026-12-23]

**Next steps**
- What. [2026-12-23]

## 2026-12-23
- **Simulations:** ...
- **Analysis:** ...
- **Scripts:** ...
- **Decisions:** ...
- **Claude:** ...
```
The date in brackets is the day the item was added. Days go newest first, right below Open items.
