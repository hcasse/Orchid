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

"""Utilty classes for Orchid."""

from enum import Enum, IntEnum, auto
import heapq
import io
import xml.sax.saxutils
import sys
import threading
import time
from typing import IO, ClassVar, Any

type Config = dict[str, Any]
type Message = dict[str, Any]


class Out:
	"""Stream to write to."""

	def write(self, text: str) -> None:
		"""Write to the stream."""
		pass


class Buffer(Out):
	"""Text buffer supporting write function."""

	def __init__(self, text = ""):
		self.text = text

	def write(self, text):
		self.text = self.text + text

	def __str__(self):
		return self.text


def buffer(fun):
	"""Call function with a buffer to generate a text content and return
	the produced text."""
	buf = Buffer()
	fun(buf)
	return str(buf)


class Interface:
	"""An interface is the abstraction of an interface of the user. It
	allows to display messages and to ask the user for information.
	The way these information is really implemented depends on the
	application itself."""
	NULL: ClassVar["Interface"]
	STD: ClassVar["Interface"]

	def clear_message(self):
		"""Clear the last message."""
		pass

	def show_info(self, message):
		"""Display generic information to the user."""
		pass

	def show_warning(self, message):
		""""Display warning to the user."""
		pass

	def show_error(self, message):
		"""Display erro message the user."""
		pass

	def ask_yes_or_no(self, message):
		""""Ask the user to answer by yes or no and return the value
		as a boolean (True for yes, False for no)."""
		pass

	def start_process(self, message):
		"""Display the start of a process with the given message.
		At startup is considered implemented at 0%."""
		pass

	def complete_process(self):
		"""End the current process."""
		pass

	def set_process(self, percent):
		"""Set the current status of the process. Percent is a number
		between 0 and 1."""
		pass


class StandardInterface(Interface):
	"""Console using standard input/output."""

	def show_info(self, message):
		sys.stderr.write(f"INFO: {message}\n")

	def show_warning(self, message):
		sys.stderr.write(f"WARNING: {message}\n")

	def show_error(self, message):
		sys.stderr.write(f"ERROR: {message}\n")

Interface.NULL = Interface()
Interface.STD = StandardInterface()
STANDARD_INTERFACE = Interface.NULL

class ProxyInterface(Interface):
	"""Interface redirecting the calls to another interface. Useful to specialize
	some methods of the interface. """

	def __init__(self, interface = STANDARD_INTERFACE):
		self.interface = interface

	def get_proxy(self):
		"""Get the proxy interface."""
		return self.interface

	def set_proxy(self, interface):
		"""Change the proxy interface."""
		self.interface = interface

	def clear_message(self):
		self.interface.clear_message()

	def show_info(self, message):
		self.interface.show_info(message)

	def show_warning(self, message):
		self.interface.show_warning(message)

	def show_error(self, message):
		self.interface.show_error(message)

	def ask_yes_or_no(self, message):
		self.interface.ask_yes_or_no(message)

	def start_process(self, message):
		self.interface.process(message)

	def complete_process(self):
		self.interface.complete_process()

	def set_process(self, percent):
		self.interface.set_process(percent)


class Observer:
	"""Observer for subject-observer pattern."""

	def update(self, subject):
		pass


class FunctionObserver(Observer):
	"""An observer implemented as a function."""

	def __init__(self, fun):
		self.fun = fun

	def update(self, subject):
		self.fun(subject)


class Subject:
	"""Observer for subject-observer pattern."""

	def __init__(self):
		self.observers = []

	def get_observers(self):
		"""Get the list of observers."""
		return self.observers

	def filter_observers(self, cls):
		"""Filter observers with the given class."""
		for obs in self.observers:
			if isinstance(obs, cls):
				yield obs

	def add_observer(self, observer):
		"""Add an observer to the subject. The observer may either implements
		Observer, or be callable (and will take the subject as parameter).

		Return the build observer that may be passed back to remove_observer()."""
		if callable(observer):
			observer = FunctionObserver(observer)
		self.observers.append(observer)
		return observer

	def remove_observer(self, observer):
		"""Remove an observer from the subject."""
		self.observers.remove(observer)

	def update_observers(self):
		"""Call the update function of the observers."""
		for observer in self.observers:
			observer.update(self)

# type of context

class Context(IntEnum):
	"""Enumeration of component context, mainly to fix lookup. The following
	contexts are supported:
	* NONE - no context.
	* TOOLBAR - window-level toolbar.
	* HEADERBAR - header of the application.
	* BUTTONBAR - buttonbar in window division.
	* STATUSBAR - status bar case.
	* MENU - popup menu.
	* MAIN - main window level.
	* ITEMBAR - level of items (typically appearing when mouse is over).
	"""
	NONE = 0
	TOOLBAR = 1
	HEADERBAR = 2
	BUTTONBAR = 3
	STATUSBAR = 4
	MENU = 5
	MAIN = 6
	ITEMBAR = 7

class Pos(IntEnum):
	"""Position of a component relatively to another one."""
	CENTER = 0
	BELOW = 1
	ABOVE = 2
	LEFT = 3
	RIGHT = 4

class Dir(IntEnum):
	"""Defines a direction."""
	NORTH = 0
	NORTH_EAST = 1
	EAST = 2
	SOUTH_EAST = 3
	SOUTH = 4
	SOUTH_WEST = 5
	WEST = 6
	NORTH_WEST = 7
	CENTER = 8

class Align(IntEnum):
	"""Define alignment of component inside its container."""
	NONE = 0
	LEFT = 1
	RIGHT = 2
	TOP = 1
	BOTTOM = 2
	CENTER = 3
	JUSTIFY = 4

class MessageType(Enum):
	"""Type of messages."""
	NONE = "none"
	ERROR = "error"
	WARN = "warn"
	INFO = "info"
	SUCCESS = "success"
	FAILURE = "failure"

	def as_css(self):
		return self.value


class Scheduler:
	"""Allows to program tasks in time. The activation of the tasks is
	performed in a daemon thread running in background."""

	class Task:
		"""A task in the scheduler."""

		def __init__(self, time, fun):
			self.time = time
			self.fun = fun
			self.valid = True

		def cancel(self):
			self.valid = False

		def __lt__(self, task):
			return self.time < task.time

		def run(self):
			if self.valid:
				self.fun()

		def __str__(self):
			return f"at {self.time}: {self.fun}"

	def __init__(self):
		self.queue = []
		self.cond = threading.Condition()
		self.thread = threading.Thread(target=self._run, daemon=True)
		self.thread.start()

	def schedule(self, delay, fun):
		"""Run the function fun in delay seconds.
		Returns the corresponding task."""
		with self.cond:
			task = Scheduler.Task(time.time() + delay, fun)
			heapq.heappush(self.queue, task)
			self.cond.notify()
			#print(f"DEBUG: schedule {task}")
			return task

	def cancel(self, task):
		"""Remove a task from the schedule."""
		task.cancel()

	def _run(self):
		"""Function running the daemon thread."""

		while True:
			with self.cond:
				while not self.queue:
					self.cond.wait()
				task = self.queue[0]
				delay = task.time - time.time()
				#print(f"DEBUG: prepare {task}")
				if delay > 0:
					self.cond.wait(timeout=delay)
					if task != self.queue[0]:
						continue
				heapq.heappop(self.queue)
				#print(f"DEBUG: run {task}")
				task.run()


def escape_attr(text: str) -> str:
	"""Escape text to be put in HTML attribute."""
	return xml.sax.saxutils.quoteattr(text)


class People:
	"""Simple class to store information about people. Useful to identify authors.
	The links is a list of pairs (media, url). Typical medias encompasses
	email, web, x, instagram, etc. Photo is an URL (realtive or absolute).

	If last_name is not provided, first_name is considered as a pseudo.

	Each parameter passed to the constructor can be found as an attribute of
	the object."""

	def __init__(self,
		first_name,
		last_name = None,
		given_name = None,
		links = None,
		photo = None
	):
		self.first_name = first_name
		self.last_name = last_name
		if given_name is None:
			if last_name is None:
				self.given_name = first_name
			else:
				self.given_name = f"{first_name} {last_name}"
		self.links = links
		self.photo = photo


class IconType(IntEnum):
	"""Type of icons."""

	# actions
	ABOUT = auto()
	ADD = auto()
	ALIGN_LEFT = auto()
	ALIGN_RIGHT = auto()
	ALIGN_CENTER = auto()
	CHAT = auto()
	CHECK = auto()
	CHECK_ALL = auto()
	CLOSE = auto()
	CONFIGURE = auto()
	CONTEXT_MENU = auto()
	COPY = auto()
	CUT = auto()
	DEBUG = auto()
	DOWNLOAD = auto()
	EJECT = auto()
	ENTER = auto()
	ERASE = auto()
	FAST_FORWARD = auto()
	FIND = auto()
	GO_BACK = auto()
	GO_FORWARD = auto()
	GO_FRONT = auto()
	GO_HOME = auto()
	INDENT = auto()
	JUSTIFY = auto()
	LEAVE = auto()
	MENU = auto()
	OPEN = auto()
	PAINT = auto()
	PASTE = auto()
	PAUSE = auto()
	PICK = auto()
	PIN = auto()
	PLAY = auto()
	PRINT = auto()
	PROCESS = auto()
	PROTECT = auto()
	QUIT = auto()
	RECORD = auto()
	REDO = auto()
	REMOVE = auto()
	REPEAT = auto()
	REPLACE = auto()
	REPLY = auto()
	RESET = auto()
	REWIND = auto()
	SAVE = auto()
	SAVE_AS = auto()
	SEARCH = auto()
	SEND = auto()
	SHOW = auto()
	SHUFFLE = auto()
	SKIP_BACKWARD = auto()
	SKIP_END = auto()
	SKIP_FORWARD = auto()
	SKIP_START = auto()
	SORT_DOWN = auto()
	SORT_UP = auto()
	STOP = auto()
	UNDO = auto()
	UNINDENT = auto()
	UPLOAD = auto()
	WORK = auto()
	ZOOM_IN = auto()
	ZOOM_OUT = auto()

	# decorators
	ADD_DECO = auto()
	REMOVE_DECO = auto()

	# symbols
	ANGRY = auto()
	FEMALE = auto()
	HAPPY = auto()
	HELP = auto()
	INFO = auto()
	LAYERS = auto()
	MALE = auto()
	NEUTRAL = auto()
	QUESTION = auto()
	QUOTE = auto()
	WARNING = auto()

	# keys
	ARROW_DOWN = auto()
	ARROW_LEFT = auto()
	ARROW_RIGHT = auto()
	ARROW_UP = auto()
	BACKSPACE = auto()
	BRACES = auto()
	SHIFT = auto()

	# objects
	ALARM = auto()
	BOOKMARK = auto()
	BOOKMARKS = auto()
	BOX = auto()
	CALENDAR = auto()
	CAMERA = auto()
	CLOCK = auto()
	DOC = auto()
	DROP = auto()
	EVENT = auto()
	FIRE = auto()
	FLAG = auto()
	FLOWER = auto()
	FULLSCREEN = auto()
	GRAPH = auto()
	HOURGLASS = auto()
	IDEA = auto()
	IMAGE = auto()
	KEY = auto()
	LOCK = auto()
	MAGIC = auto()
	MAP = auto()
	MESSAGE = auto()
	MONEY = auto()
	MUSIC = auto()
	PEOPLE = auto()
	PALETTE = auto()
	PAPERCLIP = auto()
	PATCH = auto()
	PENCIL = auto()
	PERSON = auto()
	PIECE = auto()
	PLUG = auto()
	POINT = auto()
	PROJECT = auto()
	STACK = auto()
	STAR_EMPTY = auto()
	STAR_FULL = auto()
	STATS = auto()
	STOPWATCH = auto()
	TAG = auto()
	TARGET = auto()
	TRASHCAN = auto()
	TODO = auto()
	WALL = auto()
	VIRUS = auto()

	# technology
	CODE = auto()
	CPU = auto()
	DATABASE = auto()
	DESKTOP = auto()
	ETHERNET = auto()
	FILE = auto()
	FOLDER = auto()
	HARDDISK = auto()
	HEADPHONES = auto()
	KEYBOARD = auto()
	LAPTOP = auto()
	LINK = auto()
	MICRO = auto()
	MOUSE = auto()
	PRINTER = auto()
	SCREEN = auto()
	TERMINAL = auto()
	USBKEY = auto()
	WIFI = auto()
	WINDOW = auto()

