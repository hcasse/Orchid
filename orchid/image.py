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

"""Management of images."""

from enum import IntEnum, auto

from orchid.base import Displayable, Model, Page, AbstractImage
from orchid.util import Context, Out, IconType

class Icon(AbstractImage):
	"""A standard icon. type must be an enumration constant from IconType
	or "!" prefixed string to use custom icon."""

	MODEL = Model(name="icon-model")

	def __init__(self, type: IconType, color: str|None = None):
		AbstractImage.__init__(self, self.MODEL)
		self.type = type
		self.color = color
		self.icon: AbstractImage|None = None

	def finalize(self, page: Page) -> None:
		AbstractImage.finalize(self, page)
		self.icon = page.get_theme().get_icon(self.type, self.color)

	def gen(self, out: Out) -> None:
		self.gen_in_context(out, Context.NONE)

	def gen_in_context(self, out: Out, context: Context) -> None:
		if self.icon is not None:
			self.icon.gen_in_context(out, context)


class AssetImage(AbstractImage):
	"""Image from the assets of the application or from Orchid."""

	MODEL = Model("asset-image")

	def __init__(self, path: str, width: int|None = None, height: int|None = None):
		AbstractImage.__init__(self, model = self.MODEL)
		self.path = path
		self.width = width
		self.height = height

	def gen(self, out: Out) -> None:
		out.write(f'<img src="{self.path}"')
		if self.width is not None:
			out.write(f' width="{self.width}"')
		if self.height is not None:
			out.write(f' width="{self.height}"')
		out.write(">")


type Image = AbstractImage|IconType|str

def make(image: Image) -> AbstractImage:
	"""Build an image from an image, a string (AssertImage) or an icon type
	(IconType)."""
	if isinstance(image, str):
		return AssetImage(image)
	elif isinstance(image, IconType):
		return Icon(image)
	else:
		return image
