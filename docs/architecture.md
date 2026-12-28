# Architecture

![desktop-io: reading and acting](architecture.svg)

The library reads the desktop and acts on it. Both go through the same few
channels, and most channels do both. The interfaces are in
`desktop_io/platform/base.py`, and `platform/mac` and `platform/win` have one
implementation each. `UIElement` is the exception: each system has a class of its
own, with that system's names for attributes and actions, and
`desktop_io.uitree` makes the two alike for reading.

## Layers

| Layer | Modules | What it adds |
|---|---|---|
| Steps | `ui`, `action` | `UI` finds, acts and waits for the change, as one call. `ThreadedAction` runs a series of them off the main thread, and can be cancelled |
| Parts that read | `uitree`, `wait`, `focus` | One shape of tree for both systems; waiting for what it shows; matching where the focus is |
| Parts that act | `act`, `fill`, `input` | An order of attempts, and a check: is the element really at that point, does the field now read what was written |
| `Runtime` | `runtime` | One in a process. Holds the channels, keeps output apart from the keyboard hook, runs work on the main thread |
| Channels | `platform` | The system's own calls, and nothing else |

An application may use any layer. Keyhac's `Keymap` is a `Runtime` with key
tables.

## Ways to act

They are not interchangeable: they differ in where the act goes, and in how one
that failed looks.

| | Goes to | In front? | When it fails |
|---|---|---|---|
| Accessibility: `perform_action`, `set_value` | one element | not needed, but on Windows some applications come forward by themselves | often in silence: it is accepted and nothing happens, or a web page does not hear of the value |
| Keyboard and mouse: `InputContext` | whatever has the keyboard, or is under the pointer | needed | it reaches something else |
| Clipboard, then the paste key: `fill` | whatever has the keyboard | needed | the field does not read the text back |

So `act.act_on` clicks when the screen shows that the element is really there,
then presses through accessibility, then gives it the focus. `fill.set_text`
gives the focus first, pastes, then types, and reads the field back after each.
`set_value` is only tried when it is asked for.

## Ways to read

| | Tells | Does not tell |
|---|---|---|
| Accessibility: `uitree` | what is there, by role and name, and where; also in a window behind others | what an application does not describe, such as a game |
| Focus: `FocusProvider` | which application, window and element have the keyboard | |
| Windows: `WindowProvider` | what is open, in which order, and where | what is in them |
| Clipboard: `ClipboardProvider` | what was copied | where from |
| Keyboard and mouse: `InputHook` | what the person presses, before any application has it | what it did |

## Not here

- **Pictures of a window**, and reading the text in them. (`desktop_io.capture`
  is something else: it keeps what an action printed.)
- **Keys and clicks to one window**, past the keyboard and the pointer, which
  may be behind others: `CGEventPostToPid` on macOS, `PostMessage` on Windows.

ExoHands has both of its own.
