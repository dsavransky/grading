"""Wrapper class for interacting with the Box API via the Box Python SDK (v10+).

Authenticates as a Box user via OAuth 2.0, using app credentials stored in a local
per-user configuration directory. Access and refresh tokens are saved alongside the
configuration, so the interactive browser authorization is only needed on first use
(or after the refresh token expires)."""

import json
import os
import secrets
import tempfile
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Dict, List, Optional, Union
from urllib.parse import parse_qs, urlparse

from box_sdk_gen import BoxAPIError, BoxClient, BoxOAuth, OAuthConfig
from box_sdk_gen.box.oauth import GetAuthorizeUrlOptions
from box_sdk_gen.box.token_storage import TokenStorage
from box_sdk_gen.managers.search import (
    SearchForContentContentTypes,
    SearchForContentType,
)
from box_sdk_gen.schemas import AccessToken, Item, UserFull


class JSONTokenStorage(TokenStorage):
    """Box token storage that persists the access/refresh token to a JSON file.

    The SDK's own ``FileTokenStorage`` uses ``shelve``, whose on-disk format and file
    names vary by platform. This stores the token as plain JSON, readable only by the
    owner.

    Args:
        filename (pathlib.Path):
            Full path of the JSON file in which to store the token.
    """

    def __init__(self, filename: Path) -> None:
        """Set the token file location.

        Args:
            filename (pathlib.Path):
                Full path of the JSON file in which to store the token.
        """

        self.filename = filename

    def store(self, token: AccessToken) -> None:
        """Write a token to the JSON file (owner read/write permissions only).

        Args:
            token (box_sdk_gen.schemas.AccessToken):
                Token to store.
        """

        self.filename.write_text(json.dumps(token.to_dict()))
        os.chmod(self.filename, 0o600)

    def get(self) -> Optional[AccessToken]:
        """Read the stored token, if any.

        Returns:
            box_sdk_gen.schemas.AccessToken or None:
                The stored token, or None if no token file exists.
        """

        if not self.filename.exists():
            return None

        return AccessToken.from_dict(json.loads(self.filename.read_text()))

    def clear(self) -> None:
        """Delete the stored token file, if it exists."""

        self.filename.unlink(missing_ok=True)


class Box:
    """Class for io methods for the Box API.

    Args:
        open_browser (bool):
            If interactive authorization is required, attempt to open the
            authorization URL in the default web browser (the URL is always printed
            as well). Defaults to True.
        timeout (float):
            Time (in seconds) to wait for the browser authorization to complete
            when using a localhost redirect URI. Defaults to 300.
    """

    def __init__(self, open_browser: bool = True, timeout: float = 300) -> None:
        """Load Box OAuth 2.0 app credentials and validate them against the live API.

        The configuration file is expected at ``~/.config/box/config.json`` on POSIX
        systems, or ``%APPDATA%\\box\\config.json`` on Windows, and must contain the
        keys ``client_id``, ``client_secret``, and ``redirect_uri``. Tokens are stored
        in ``tokens.json`` in the same directory. If no stored tokens exist, or the
        stored tokens are rejected (e.g., the refresh token has expired), interactive
        authorization via :py:meth:`authorize` is run. Authentication is validated by
        retrieving the authenticated user (a read-only request).

        Args:
            open_browser (bool):
                If interactive authorization is required, attempt to open the
                authorization URL in the default web browser (the URL is always
                printed as well). Defaults to True.
            timeout (float):
                Time (in seconds) to wait for the browser authorization to complete
                when using a localhost redirect URI. Defaults to 300.
        """

        cdir = "box"

        if os.name == "nt":
            config_dir = Path(os.environ["APPDATA"], cdir)
        else:
            config_dir = Path(Path.home(), ".config", cdir)

        configfile = config_dir / "config.json"

        assert configfile.exists(), f"Cannot locate config file at {configfile}."
        assert os.access(configfile, os.R_OK), (
            f"Config file at {configfile} exists but is not readable."
        )

        config: Dict[str, str] = json.loads(configfile.read_text())
        for key in ("client_id", "client_secret", "redirect_uri"):
            assert key in config, f"Config file at {configfile} is missing '{key}'."

        self.redirect_uri = config["redirect_uri"]
        self.open_browser = open_browser
        self.timeout = timeout
        self.token_storage = JSONTokenStorage(config_dir / "tokens.json")
        self.auth = BoxOAuth(
            OAuthConfig(
                client_id=config["client_id"],
                client_secret=config["client_secret"],
                token_storage=self.token_storage,
            )
        )
        self.client: BoxClient = BoxClient(auth=self.auth)

        if self.token_storage.get() is None:
            self.authorize()

        # Validate authentication with a single read-only call. The SDK refreshes an
        # expired access token automatically; if the refresh token is also no longer
        # valid, discard the stored tokens and re-authorize.
        try:
            self.user: UserFull = self.client.users.get_user_me()
        except BoxAPIError:
            self.token_storage.clear()
            self.authorize()
            self.user = self.client.users.get_user_me()

    def authorize(self) -> None:
        """Run the interactive OAuth 2.0 authorization flow and store the tokens.

        Prints (and, if ``open_browser`` is set, opens) the Box authorization URL.
        If the redirect URI points to ``localhost`` or ``127.0.0.1``, a temporary local
        HTTP server captures the authorization code from Box's redirect
        automatically. Otherwise, the user is prompted to paste the full URL of the
        page Box redirected to (or just the value of its ``code`` parameter). Box
        authorization codes expire 30 seconds after issue, so this must be done
        promptly.
        """

        state = secrets.token_urlsafe(16)
        url = self.auth.get_authorize_url(
            options=GetAuthorizeUrlOptions(redirect_uri=self.redirect_uri, state=state)
        )
        print(f"Authorize cornellGrading to access Box by visiting:\n{url}")
        if self.open_browser:
            webbrowser.open(url)

        redirect = urlparse(self.redirect_uri)
        params: Dict[str, str] = {}

        if redirect.hostname in ("localhost", "127.0.0.1"):

            class RedirectHandler(BaseHTTPRequestHandler):
                """Capture the query parameters of Box's authorization redirect."""

                def do_GET(self) -> None:
                    """Record the redirect parameters and show a confirmation page."""

                    query = parse_qs(urlparse(self.path).query)
                    # Ignore unrelated requests (e.g., favicon or browser preconnect)
                    if "code" in query or "error" in query:
                        params.update({k: v[0] for k, v in query.items()})
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain")
                    self.end_headers()
                    self.wfile.write(
                        b"Box authorization received. You may close this window."
                    )

                def log_message(self, format: str, *args) -> None:
                    """Suppress per-request logging to stderr.

                    Args:
                        format (str):
                            Log message format string (unused).
                        *args:
                            Log message arguments (unused).
                    """

            print("Waiting for authorization...")
            with HTTPServer(
                (redirect.hostname, redirect.port or 80), RedirectHandler
            ) as server:
                server.timeout = 5
                waited = 0.0
                while "code" not in params and "error" not in params:
                    assert waited < self.timeout, (
                        "Timed out waiting for Box authorization."
                    )
                    server.handle_request()
                    waited += server.timeout
        else:
            response = input("Paste the URL you were redirected to (or the code): ")
            response = response.strip()
            if "code=" in response:
                params = {
                    k: v[0] for k, v in parse_qs(urlparse(response).query).items()
                }
            else:
                params = {"code": response, "state": state}

        assert "error" not in params, (
            f"Box authorization failed: {params.get('error_description', params)}"
        )
        assert params.get("state") == state, (
            "Box authorization response state does not match request."
        )

        self.auth.get_tokens_authorization_code_grant(params["code"])
        print("Box authorization successful.")

    def get_folder_id(self, path: str, parent_id: Optional[str] = None) -> str:
        """Find the id of a Box folder from its name or a path of folder names.

        Args:
            path (str):
                Folder name, or several folder names joined by ``/`` (e.g.,
                ``"PhD/Round 1/Completed Spreadsheets"``). Names must match exactly.
            parent_id (str, optional):
                Id of the folder that ``path`` starts in. If None (default), the
                first folder in ``path`` is found by searching all of the content
                the user can access, and must have a unique name.

        Returns:
            str:
                Id of the last folder in ``path``.

        Raises:
            FileNotFoundError:
                If any folder in ``path`` cannot be found.
            ValueError:
                If ``parent_id`` is None and more than one folder matches the first
                name in ``path``.

        Example:
            >>> box = Box()
            >>> top = box.get_folder_id("Admissions 2026")
            >>> sub = box.get_folder_id("PhD/Round 1", parent_id=top)
        """

        names = [name for name in path.split("/") if name]
        assert names, "Folder path must contain at least one folder name."

        if parent_id is None:
            first = names.pop(0)
            matches = []
            offset = 0
            while True:
                res = self.client.search.search_for_content(
                    query=f'"{first}"',
                    type=SearchForContentType.FOLDER,
                    content_types=[SearchForContentContentTypes.NAME],
                    fields=["id", "type", "name", "path_collection"],
                    limit=200,
                    offset=offset,
                )
                entries = res.entries or []
                matches += [e for e in entries if e.name == first]
                offset += len(entries)
                if not entries or offset >= (res.total_count or 0):
                    break

            if not matches:
                raise FileNotFoundError(f"Could not find Box folder '{first}'.")
            if len(matches) > 1:
                locations = [
                    "/".join([p.name for p in m.path_collection.entries] + [m.name])
                    if m.path_collection
                    else m.name
                    for m in matches
                ]
                raise ValueError(
                    f"Found {len(matches)} Box folders named '{first}': "
                    + "; ".join(locations)
                )
            parent_id = matches[0].id

        for name in names:
            subfolders = [
                item
                for item in self.list_folder(parent_id)
                if item.type == "folder" and item.name == name
            ]
            if not subfolders:
                raise FileNotFoundError(
                    f"Could not find folder '{name}' (in path '{path}') on Box."
                )
            parent_id = subfolders[0].id

        return parent_id

    def list_folder(self, folder_id: str) -> List[Item]:
        """List everything in a Box folder (files, folders, and web links).

        Args:
            folder_id (str):
                Id of the folder to list. The id of the user's root folder is "0".

        Returns:
            list(box_sdk_gen.schemas.Item):
                The items in the folder. Each has ``id``, ``type``, ``name`` and
                ``size`` attributes, and files and folders also have
                ``modified_at`` and ``content_modified_at`` (datetimes).
        """

        items: List[Item] = []
        marker = None
        while True:
            res = self.client.folders.get_folder_items(
                folder_id,
                fields=[
                    "id",
                    "type",
                    "name",
                    "size",
                    "modified_at",
                    "content_modified_at",
                ],
                usemarker=True,
                marker=marker,
                limit=1000,
            )
            items += res.entries or []
            marker = res.next_marker
            if not marker:
                break

        return items

    def download_file(
        self,
        file_id: str,
        local_path: Union[str, Path],
        mtime: Optional[datetime] = None,
    ) -> None:
        """Download a Box file, overwriting any existing local file.

        The download is written to a temporary file in the same directory, which
        then replaces ``local_path``. An interrupted download does not leave a
        partial file behind.

        Args:
            file_id (str):
                Id of the Box file to download.
            local_path (str or pathlib.Path):
                Where to save the file. Its directory must already exist.
            mtime (datetime.datetime, optional):
                If set, the downloaded file's access and modification times are set
                to this (e.g., the Box file's ``content_modified_at``). Defaults to
                None (times are left as when the download finished).
        """

        local_path = Path(local_path)
        fd, tmpname = tempfile.mkstemp(dir=local_path.parent, suffix=".part")
        try:
            with os.fdopen(fd, "wb") as f:
                self.client.downloads.download_file_to_output_stream(file_id, f)
            os.chmod(tmpname, 0o644)
            os.replace(tmpname, local_path)
        except BaseException:
            Path(tmpname).unlink(missing_ok=True)
            raise

        if mtime is not None:
            os.utime(local_path, (mtime.timestamp(), mtime.timestamp()))
