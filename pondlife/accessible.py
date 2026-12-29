"""What screen readers and other assistive technologies are told about widgets."""

from gi.repository import Gtk


def set_accessible_name(widget: Gtk.Accessible, name: str) -> None:
    """Name a widget that has no label or tooltip of its own."""
    widget.update_property([Gtk.AccessibleProperty.LABEL], [name])


def set_accessible_description(widget: Gtk.Accessible, description: str) -> None:
    widget.update_property([Gtk.AccessibleProperty.DESCRIPTION], [description])
