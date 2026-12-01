"""Migrate local notification settings to a canonical YAML document."""

import argparse
from pathlib import Path
import sys

import yaml


_MAPPING_TAG = "tag:yaml.org,2002:map"
_STRING_TAG = "tag:yaml.org,2002:str"
_BOOLEAN_TAG = "tag:yaml.org,2002:bool"


class SettingsLoader(yaml.SafeLoader):
    """Load mappings, strings and booleans with unique mapping keys."""

    def construct_object(self, node, deep=False):
        """Construct only values supported by the settings schema."""
        if node.tag == _BOOLEAN_TAG:
            # PyYAML raises KeyError for unrecognized values tagged !!bool.
            spelling = self.construct_scalar(node).lower()
            value = self.bool_values.get(spelling)
            if value is None:
                raise ValueError("Invalid YAML boolean")
            return value
        if node.tag in (_MAPPING_TAG, _STRING_TAG):
            return super().construct_object(node, deep=deep)
        raise ValueError("Settings YAML supports mappings, strings and booleans")

    def construct_mapping(self, node, deep=False):
        """Check all keys for duplicates before constructing the mapping."""
        if not isinstance(node, yaml.MappingNode):
            raise ValueError("Expected a YAML mapping")

        value_nodes_by_key = {}
        for key_node, value_node in node.value:
            if key_node.tag != _STRING_TAG:
                raise ValueError("Settings keys must be strings")
            key = self.construct_scalar(key_node)
            if key in value_nodes_by_key:
                raise ValueError(f"Duplicate YAML key {key!r}")
            value_nodes_by_key[key] = value_node

        return {
            key: self.construct_object(value_node, deep=deep)
            for key, value_node in value_nodes_by_key.items()
        }


def migrate_settings(document):
    """Normalize legacy or current settings while preserving an explicit opt-out."""
    if not isinstance(document, dict):
        raise ValueError("Expected a settings mapping")
    if "notifications" in document:
        if len(document) != 1:
            raise ValueError("The root must contain only notifications in the nested form")
        document = document["notifications"]
        if not isinstance(document, dict):
            raise ValueError("notifications must be a mapping")

    if document.keys() - {"email", "enabled"}:
        raise ValueError("Expected only email and optional enabled settings")
    email = document.get("email")
    if not isinstance(email, str) or not email:
        raise ValueError("email must be a non-empty string")
    enabled = document.get("enabled", True)
    if not isinstance(enabled, bool):
        raise ValueError("enabled must be a YAML boolean")
    return {"notifications": {"email": email, "enabled": enabled}}


def main():
    """Read one UTF-8 YAML file and print the validated migration."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", metavar="PATH", type=Path, help="settings YAML file")
    args = parser.parse_args()

    try:
        source = args.path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        parser.exit(1, f"{parser.prog}: cannot read {str(args.path)!r} as UTF-8: {error}\n")

    try:
        document = yaml.load(source, Loader=SettingsLoader)
        result = migrate_settings(document)
    except (yaml.YAMLError, ValueError, RecursionError) as error:
        parser.exit(1, f"{parser.prog}: invalid settings YAML: {error}\n")

    output = yaml.safe_dump(result, default_flow_style=False, sort_keys=False)
    sys.stdout.write(output)


if __name__ == "__main__":
    main()
