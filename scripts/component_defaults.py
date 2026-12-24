"""Extension of griffe for the default values of the components in the API reference.

griffe reads the source code, where an argument has the default value of the base class.
The JSON schema, which griffe_pydantic adds, has the default value of the component.
"""

import copy
import json
from typing import Any

import griffe


class ComponentDefaults(griffe.Extension):
    """Display the default values and descriptions of the JSON schema."""

    def on_package(self, *, pkg: griffe.Module, **kwargs: Any) -> None:
        if pkg.name != "rtflite":
            return
        for component in pkg["input"].classes.values():
            schema = json.loads(component.extra["griffe_pydantic"].get("schema", "{}"))
            for name, field in schema.get("properties", {}).items():
                member = component.all_members[name]
                if member.is_alias:
                    # The components inherit the same argument with different values
                    member = copy.copy(member.final_target)
                    # Inherited arguments are displayed after the other ones
                    member.lineno = None
                    component.set_member(name, member)
                if "default" in field:
                    member.value = repr(field["default"])
                if member.docstring is None and "description" in field:
                    member.docstring = griffe.Docstring(
                        field["description"], parent=member
                    )
