import configparser
import contextlib
import os
import stat

import pymssql

_SECTION = "mssql"
_REQUIRED_KEYS = ("server", "database", "user", "password")


class ConfigError(Exception):
    """Raised when a config file is missing, malformed, or insecure."""


def _check_permissions(path, fd=None):
    mode = (os.fstat(fd) if fd is not None else os.stat(path)).st_mode
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        fix = "700" if stat.S_ISDIR(mode) else "600"
        raise ConfigError(
            f"{path} is accessible by others. Fix with: chmod {fix} {path}"
        )


def _read_config(profile):
    if os.sep in profile or profile.startswith("."):
        raise ConfigError(f"Invalid profile name: {profile}")
    config_dir = os.path.expanduser("~/.config/mssql-auth")
    config_path = os.path.join(config_dir, f"{profile}.conf")

    try:
        _check_permissions(config_dir)
    except FileNotFoundError:
        pass

    parser = configparser.RawConfigParser()
    try:
        with open(config_path, encoding="utf-8") as f:
            _check_permissions(config_path, fd=f.fileno())
            parser.read_file(f)
    except FileNotFoundError:
        raise ConfigError(
            f"Config file not found: {config_path}\n"
            f"Create it with a [{_SECTION}] section and keys: "
            + ", ".join(_REQUIRED_KEYS)
        ) from None

    if not parser.has_section(_SECTION):
        raise ConfigError(f"Missing [{_SECTION}] section in {config_path}")

    config = dict(parser[_SECTION])
    missing = [k for k in _REQUIRED_KEYS if k not in config]
    if missing:
        raise ConfigError(
            f"Missing keys in {config_path}: {', '.join(missing)}"
        )

    return config


@contextlib.contextmanager
def connect(profile):
    """Context manager that returns a pymssql connection with credentials
    injected from the named profile.

    Usage::

        from mssql_auth.client import connect

        with connect(profile="myprofile") as conn:
            cursor = conn.cursor(as_dict=True)
            cursor.execute("SELECT TOP 10 * FROM some_table")
            rows = cursor.fetchall()
    """
    config = _read_config(profile)
    conn = pymssql.connect(
        server=config["server"],
        port=config.get("port", "1433"),
        database=config["database"],
        user=config["user"],
        password=config["password"],
    )
    try:
        yield conn
    finally:
        conn.close()
