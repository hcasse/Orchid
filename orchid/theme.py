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

"""Base class of themes."""

from orchid.base import Model
from orchid.image import IconType, AbstractImage
from orchid.util import MessageType

class Theme(Model):
	"""A theme represented a set of assorted resource to display the UI."""

	def __init__(self,
		name: str|None = None,
		parent: "Theme|None" = None,
		style: str = "",
		script: str = "",
		style_paths: list[str] = [],
		script_paths: list[str] = []
	):
		Model.__init__(self, name, parent, style, script, style_paths, script_paths)

	def get_name(self) -> str|None:
		"""Get the name of the theme."""
		return self.name

	def get_icon(self, type: IconType, color: str|None = None) -> AbstractImage:
		"""Get an icon by type. Possibly with a color if the icon is monochrom."""
		return AbstractImage.NULL_IMAGE

	def get_dialog_icon(self, type: MessageType, size: int = 32) -> AbstractImage:
		"""Get the icon for a dialog. type must be one of MessageType
		enumeration value. May return None if the type is not supported."""
		return AbstractImage.NULL_IMAGE

