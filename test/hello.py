#!/usr/bin/python3

"""Hello World test."""

import orchid as orc

class MyPage(orc.Page):

	def __init__(self, app):
		orc.Page.__init__(
			self,
			orc.VGroup([
				orc.Label("Hello, World!"),
				orc.Button("Quit", on_click=self.do_close)
			]),
			app = app
		)

	def do_close(self):
		print("DEBUG: close!")
		self.close()

orc.Application("Hello World", first=MyPage).run()

