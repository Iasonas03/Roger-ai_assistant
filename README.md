# Roger

A personal AI assistant that runs locally on my computer. It speaks Greek, organizes my tasks, and learns how much time they actually take me.

Conversations and notes stay on my computer because the model runs locally using [Ollama](https://ollama.com).

## What does he do?

- He converses in Greek and remembers whatever you ask him to remember.
- He manages assignments with deadlines and estimates the time required.
- He creates a schedule based on your availability and tells you what won’t fit.
- After three completed tasks, it adjusts your time estimates based on how long they actually took.
- It stays next to the Windows clock and reminds you of upcoming deadlines when you turn on your computer or when you return after half an hour.

## Example

```
/networks report assignment | Thursday | 2 hours
/schedule: 3 hours, 6:00 PM
/I worked on it for 1 hour
/It took 1 hour and 20 minutes
/how many
```

The `/help` command displays all commands.

## Installation (Windows)

1. Python 3 is required.
2. For the icon: `py -3 -m pip install pystray pillow`
3. `tray.py` expects Ollama (the zip version) to be in the `roger-ollama` folder, inside your home directory. It starts it in the background on port 11435 and shuts it down along with itself.
4. The model must be downloaded to that Ollama instance. Which one to use is specified in `config.json`—in this case, `gemma3:4b`.
5. Run `py -3 tray.py` and click the icon.

## How is it made?

| File | What it does |
|---|---|
| `roger.py` | the on-screen conversation |
| `brain.py` | the connection to the model, using a thread so that Ctrl+C stops the response |
| `skills.py` | the commands, one function for each |
| `planner.py` | deadlines, schedule, and how it learns response times |
| `memory.py` | storage of notes, tasks, and conversation |
| `tray.py` | icon, notifications, and launching Ollama |
| `config.json` | name, personality, and model |

The schedule for the day is calculated by code rather than the model, so the times are always correct.

The `memory.json` file is generated automatically; it is not encrypted and is not uploaded to GitHub.

## Next Steps

- Integration with Google Calendar
- Tasks from casual conversation, e.g., “Remind me tomorrow to...”
- Mobile access

The code was written with the help of Claude as a project to learn how to build an assistant like this.
