#
#	This file is part of Orchid.
#
#    Orchid is free software: you can redistribute it and/or modify
#	it under the terms of the GNU Lesser General Public License as
#	published by the Free Software Foundation, either version 3 of the
#	License, or (at your option) any later version.
#
#	Orchid is distributed in the hope that it will be useful, but
#	WITHOUT ANY WARRANTY; without even the implied warranty of
#	MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
#	GNU Lesser General Public License for more details.
#
#	You should have received a copy of the GNU Lesser General Public
#	License along with Orchid. If not, see <https://www.gnu.org/licenses/>.
#

"""Classes in charge of HTTP communication."""

from functools import partial
from http.cookies import SimpleCookie
import http.server
import io
import json
import mimetypes
import os.path
import re
import threading
import time
from typing import Any, Callable
from urllib.parse import urlparse
import webbrowser

from orchid.util import Scheduler, Out, Message, Config

type DelayFun = Callable[[], None]
io.BufferedIOBase


class Session:
	"""A connection session that is checked from time to time."""

	def check(self) -> None:
		"""Invoke checking to a session for used connection."""
		pass

	def on_crash(self, page: "PageProvider", exn) -> str:
		"""Called if the page crash."""
		return ""


class Provider:
	"""Interface of objects providing content. Each provider is
	associated with one or zero paths on the server."""

	def __init__(self, mime: str|None = None):
		self.mime = mime

	def prepare(self, handler: "Handler") -> "Provider":
		"""Called to let the provider to prepare and returns the
		prepared provider."""
		return self

	def add_headers(self, handler: "Handler") -> None:
		"""Called to let the provider to add headers on the given
		HTTPHandler."""
		if self.mime is not None:
			handler.send_header("Content-type", self.mime)

	def get_return_code(self) -> int:
		"""Get the return code. Default return 200."""
		return 200

	def gen(self, out: io.BufferedIOBase) -> None:
		"""Called to  generate the content to the given output."""
		pass


class RedirectProvider(Provider):
	"""Provider redirecting to a new page."""

	def __init__(self, to: str):
		Provider.__init__(self)
		self.to = to

	def get_return_code(self) -> int:
		return 301

	def add_headers(self, handler: "Handler") -> None:
		Provider.add_headers(self, handler)
		handler.send_header("Location", self.to)


class FileProvider(Provider):
	"""Provider providing a file from the file system."""

	def __init__(self, path: str, mime: str|None = None):
		if mime is None:
			mime = mimetypes.guess_type(path)[0]
		Provider.__init__(self, mime)
		self.path = path

	def gen(self, out: io.BufferedIOBase) -> None:

		# send text file
		if self.mime in TEXT_MIMES:
			with open(self.path, encoding="utf-8") as file:
				for l in file:
					out.write(bytes(l, "utf-8"))

		# send binary file
		else:
			with open(self.path, "rb") as file:
				while True:
					b = file.read(4096)
					if b == b'':
						break
					else:
						out.write(b)


class TextProvider(Provider):
	"""Provider providing plain text message."""

	def __init__(self, text: str, mime: str = "text/plain"):
		Provider.__init__(self, mime)
		self.text = text

	def gen(self, out: io.BufferedIOBase) -> None:
		out.write(bytes(self.text, 'utf-8'))


GEN_RE: re.Pattern = re.compile(r"^\s+<\?\s+(\S+)\s+\?>\s+$")

TEXT_MIMES: set[str] = {
	"application/javascript",
	"text/css",
	"text/csv",
	"text/html",
	"text/javascript",
	"text/plain",
	"text/xml"
}


class PageProvider(Provider):
	"""Provider generating an HTML page."""

	def __init__(self, id: str, uuid: str):
		Provider.__init__(self, "text/html")
		self.id = id
		self.uuid = uuid

	def receive(self, messages: list[Message], handler: "Handler") -> list[Message]:
		"""Called to handle messages."""
		return []

	def get_session(self) -> None|Session:
		"""Get the session of the page."""
		return None

	def get_id(self) -> str:
		return self.id

	def get_uuid(self) -> str:
		return self.uuid


class Manager:
	"""Orchid server manager."""

	def __init__(self) -> None:
		self.config: Config = {}
		self.dirs: list[str] = []
		self.pages: dict[str, PageProvider] = {}
		self.uuid_map: dict[str, PageProvider] = {}
		self.paths: dict[str, Provider] = {}
		self.sessions: list[Session] = []
		self.check_time: int = 0
		self.check_thread = None
		self.is_server: bool = False
		self.super: threading.Thread|None = None
		self.proxy: str = ""
		self.prefix: str = ""
		self.scheduler = Scheduler()
		self.session_task = None

	def configure(self, config: Config) -> None:
		"""Called to configure the manager."""
		self.config = config
		self.dirs = config['dirs']
		self.check_time = self.config['session_check_time']
		self.is_server = config['server']
		self.proxy = config['proxy']
		self.prefix = urlparse(self.proxy).path
		self.paths[""] = RedirectProvider(self.proxy + "/")

	def schedule(self, delay: float, fun: DelayFun) -> Scheduler.Task:
		"""Schedule a call to fun in delay seconds.
		Return the scheduler task."""
		return self.scheduler.schedule(delay, fun)

	def add_path(self, path: str, prov: Provider) -> None:
		"""Add a path with the given provider. May override an existing one."""
		self.paths[path] = prov

	def remove_path(self, path: str) -> None:
		"""Remove aprovided path."""
		del self.paths[path]

	def add_file(self, upath: str, rpath: str, mime: str|None = None) -> Provider:
		"""Add a provided file (at upath) served as web rpath with the passed
		MIME type."""
		prov = FileProvider(rpath, mime)
		self.paths[upath] = prov
		return prov

	def add_text_file(self, path: str, text: str, mime: str = "text/plain") -> Provider:
		"""Server at URL path as the text as is with passed MIME."""
		prov = TextProvider(text, mime)
		self.paths[path] = prov
		return prov

	def add_provider(self, path: str, prov: Provider) -> Provider:
		"""Add a provided at the passed path."""
		self.paths[path] = prov
		return prov

	def page_path(self, page: PageProvider) -> str:
		"""Build the name of page as it will be served by the server."""
		return "/page/" + page.get_id()

	def record_page(self, page: PageProvider) -> None:
		"""Record a served page with the passed provided."""
		self.pages[page.get_id()] = page
		#page.manager = self
		self.paths[self.page_path(page)] = page
		self.uuid_map[page.get_uuid()] = page

	def add_page(self, page: PageProvider) -> Provider:
		"""Add a page to be served."""
		self.record_page(page)
		return page

	#def add_app(self, app):
	#	"""Add a an application to be served basically with its index page."""
	#	prov = AppProvider(app, self)
	#	self.paths[f"/app/{app.name}"] = prov
	#	return prov

	def remove_page(self, page: PageProvider) -> None:
		"""Remove a served page."""
		del self.pages[page.get_id()]
		del self.paths[self.page_path(page)]
		del self.uuid_map[page.get_uuid()]

	def get_dirs(self) -> list[str]:
		"""Get the list of directories looked to find a static file."""
		return self.dirs

	def is_completed(self) -> bool:
		"""Test if the server task is completed (no server option and no more
		page to serve)."""
		if self.config['server']:
			return False
		else:
			return not self.pages

	def get(self, path: str) -> Provider|None:
		"""Get the provider matching the page. Return None if no provider
		can be found."""
		slashed = path.endswith("/")
		path = os.path.normpath(path)[len(self.prefix):]
		if slashed and not path.endswith("/"):
			path = path + "/"
		try:
			return self.paths[path]
		except KeyError:
			for dir in self.dirs:
				rpath = dir + path
				if os.path.exists(rpath):
					prov = FileProvider(rpath)
					self.paths[path] = prov
					if self.config['debug']:
						print(f"DEBUG: {path} resolved to {rpath}!")
					return prov
			return None

	def get_page(self, id: str) -> PageProvider:
		"""Get provider for the page."""
		return self.pages[id]

	def get_by_uuid(self, uuid: str) -> Provider|None:
		"""Get a page by its UUID."""
		try:
			return self.uuid_map[uuid]
		except KeyError:
			return None

	def add_session(self, session: Session) -> None:
		"""Add a session to the server manager."""
		self.sessions.append(session)

	def remove_session(self, session: Session) -> None:
		"""Remove a session from the server manager."""
		self.sessions.remove(session)
		if not self.sessions and not self.is_server:
			os._exit(0)

	def check_connections(self) -> None:
		"""Check which session connections needs to be released."""
		while True:
			time.sleep(self.check_time)
			for session in self.sessions:
				session.check()


class MyServer(http.server.HTTPServer):
	"""My server containing a manager."""

	def __init__(self,
		manager: Manager,
		host: str,
		port: int,
		handler: type[http.server.SimpleHTTPRequestHandler]
	):
		http.server.HTTPServer.__init__(self, (host, port), handler)
		self.manager = manager


class Handler(http.server.SimpleHTTPRequestHandler):
	"""Handler for a connection."""

	def write(self, text: str) -> None:
		self.wfile.write(bytes(text, "utf-8"))

	def do_POST(self) -> None:
		assert isinstance(self.server, MyServer)
		debug = self.server.manager.config['debug']
		length = int(self.headers['content-length'])
		data = self.rfile.read(length)
		msg = json.loads(data)
		if debug:
			print("DEBUG: receive ", msg)
		try:
			page = self.server.manager.get_page(msg["page"])
		except KeyError:
			self.log_error(f"malformed message: {msg}")
			return
		try:
			answers = page.receive(msg["messages"], self)
			self.send_response(200)
			self.send_header("Content-type", "application/json")
			self.end_headers()
			s = json.dumps({"status": "ok", "answers": answers})
			if debug:
				print("DEBUG: answer ", s)
			self.wfile.write(s.encode("utf-8"))
		except Exception as exn:
			session = page.get_session()
			assert session is not None
			url = session.on_crash(page, exn)
			self.send_response(500)
			self.send_header("Content-type", "text/plain")
			self.end_headers()
			if url:
				if not urlparse(url).scheme:
					url = self.server.manager.prefix + url
				self.wfile.write(url.encode('utf-8'))

	def do_GET(self) -> None:
		#print("DEBUG: headers =", self.headers)
		assert isinstance(self.server, MyServer)
		debug = self.server.manager.config['debug']
		prov = self.server.manager.get(self.path)
		if prov is None:
			self.log_error(f"bad path: {self.path.replace('%', '%%')}")
			self.send_response(404)
			self.end_headers()
			if debug:
				print("DEBUG: request processed!")
		else:
			prov = prov.prepare(self)
			self.send_response(prov.get_return_code())
			prov.add_headers(self)
			self.end_headers()
			prov.gen(self.wfile)
			if debug:
				print("DEBUG: request processed!")

	def log_message(self, format, *args):
		debug = self.server.manager.config['debug']
		if debug:
			http.server.SimpleHTTPRequestHandler.log_message(self, format, *args)


type GenFun = Callable[[Manager], Provider]

class FunProvider(Provider):
	"""Provided for an application generating a new session and its
	index page."""

	def __init__(self, fun: GenFun, man: Manager):
		Provider.__init__(self, "text/html")
		self.fun = fun
		self.man = man

	def prepare(self, handler: Handler) -> Provider:

		# look for the cookie
		if "Cookie" not in handler.headers:
			return self
		cookie = SimpleCookie()
		cookie.load(handler.headers["Cookie"])
		if "orchid" not in cookie:
			return self
		uuid = cookie["orchid"].value

		# look for reloading page
		prov = self.man.get_by_uuid(uuid)
		if prov is not None:
			return prov
		else:
			#session = self.app.new_session(self.man)
			#page = session.get_index()
			#page.gen(self)
			return self.fun(self.man)

	#def gen(self, out):
	#	self.out = out
	#	page = None
	#	self.out = None

	#def write(self, text):
	#	self.out.write(text.encode('utf-8'))


def open_browser(host: str, port: int, standlone: bool) -> None:
	time.sleep(.5)
	if standlone:
		webbrowser.open_new(f"http://{host}:{port}")
	else:
		webbrowser.open(f"http://{host}:{port}")

DEFAULT_CONFIG: dict[str, Any] = {
	'host': '0.0.0.0', #'localhost',
	'port': 0,
	'dirs': ["."],
	'browser': True,
	'server': False,
	'session_timeout': 120 * 60,
	'session_check_time': 10 * 60,
	'debug': False,
	'proxy': None,
	'standalone': False
}

def run(manager: Manager, **args) -> None:
	"""Run the UI with the following configuration items:
	* debug -- run in debugging mode,
	* host -- name of the host,
	* port -- port to use,
	* dirs -- list of directories to get files,
	* browser -- if true, open the index page in a browser,
	* server -- if true, run as a server (no stop on last page close),
	* session_timeout -- time-out (in s) of a session,
	* session_check_time -- time (in s) to check for end of a session,
	* standalone -- if True, open the application in its own browser,
	* proxy -- when Orchid is behind a proxy, the address in the proxy.

	If behind a reverse-proxy (like generic HTTP server), the proxy address is
	used to let Javascript pass message to this address. The link inside inside
	generated HTML will be relative to this path.

	Any other application parameter can also be passed this way.
	"""

	# build the configuration
	config = dict(DEFAULT_CONFIG)
	for (k, x) in args.items():
		config[k] = x
	if config["proxy"] is None:
		config["proxy"] = f"http://{config['host']}:{config['port']}"
	debug = config["debug"]

	# build the manager
	my_assets = os.path.realpath(os.path.join(os.path.dirname(__file__), "assets"))
	config = dict(config)
	config["dirs"] = config["dirs"] + [my_assets]
	manager.configure(config)
	if debug:
		print(f"DEBUG: config = {config}")

	# build the server
	server = MyServer(manager, config['host'], config['port'], Handler)
	sname = server.socket.getsockname()
	if config['server']:
		print(f"Server on {sname[0]}:{sname[1]}")

	# launch browser if required
	if config['browser']:
		threading.Thread(target=partial(open_browser, sname[0], sname[1], config['standalone'])) \
			.start()

	# launch supervisor
	if config['server']:
		manager.super = threading.Thread(
			target=manager.check_connections,
			name = "supervisor",
			daemon = True)
		manager.super.start()

	# launch the server
	try:
		server.serve_forever()
	except KeyboardInterrupt:
		pass
	server.server_close()
