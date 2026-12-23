"""`UI.menu`'s path through a menu bar, read as macOS reads Safari's: one level at a time."""

import types

import pytest

from desktop_io import ui as ui_module
from desktop_io.ui import UI, _menu_level
from desktop_io.uitree import UINode


def item(name, *items):
    """A menu item, or a bar item, and the menu under it (a nameless AXMenu)."""
    node = UINode(role="AXMenuItem", name=name)
    if items:
        node.children = [UINode(role="AXMenu", name=None, children=list(items))]
    return node


def safari_bar():
    apple = item("Apple", item("About This Mac"),
                 item("Recent Items", item("Safari"), item("TextEdit")),
                 item("Force Quit Safari"))
    app = item("Safari", item("About Safari"), item(None), item("Hide Safari"),
               item("Quit Safari"), item("Quit and Keep Windows"))
    file = item("File", item("New Window"), item("Close Window"))
    return UINode(role="AXMenuBar", children=[apple, app, file])


class Element:
    def __init__(self, bar):
        self.bar = bar

    def menu_bar(self):
        return self.bar


def a_ui(monkeypatch, focused_element, focus_element=None):
    bar = safari_bar()
    monkeypatch.setattr("desktop_io.uitree.get_ui_tree", lambda element, max_depth: bar)
    provider = types.SimpleNamespace(
        get_focus=lambda: types.SimpleNamespace(element=focus_element))
    ui = UI(types.SimpleNamespace(_focus_provider=provider))
    monkeypatch.setattr(ui, "focused", lambda: types.SimpleNamespace(element=focused_element))
    return ui


def test_a_path_goes_down_one_level_at_a_time(monkeypatch):
    ui = a_ui(monkeypatch, Element("the bar"))
    # Not the recent "Safari" in the Apple menu, which has no "Quit Safari" under it.
    assert ui._menu_item(("Safari", "Quit Safari")).name == "Quit Safari"
    assert ui._menu_item(("File", "Close Window")).name == "Close Window"
    assert ui._menu_item(("Safari", "Close Window")) is None
    assert ui._menu_item(("Quit Safari",)) is None   # not a menu of the bar


def test_with_nothing_focused_the_menu_bar_comes_from_the_focus_key_tables_see(monkeypatch):
    # Safari with a page in front: no element has the keyboard focus.
    ui = a_ui(monkeypatch, None, focus_element=Element("the bar"))
    assert ui._menu_item(("Safari", "Quit Safari")).name == "Quit Safari"


def test_no_menu_bar_at_all_still_says_so(monkeypatch):
    ui = a_ui(monkeypatch, None, focus_element=None)
    with pytest.raises(ValueError, match="no menu bar"):
        ui._menu_item(("File", "Close Window"))


def test_a_menus_items_are_looked_up_through_its_nameless_menu():
    bar = safari_bar()
    assert [n.name for n in _menu_level(bar)] == ["Apple", "Safari", "File"]
    assert [n.name for n in _menu_level(bar.children[2])] == ["New Window", "Close Window"]
