import re
import unittest

import profile_data as profile
from app import handle


class HomePage(unittest.TestCase):
    def test_home_page_opens(self):
        self.assertEqual(handle("GET", "/")[0], 200)

    def test_a_shared_link_with_extra_text_opens_too(self):
        self.assertEqual(handle("GET", "/?from=linkedin")[0], 200)

    def test_every_project_is_on_the_page(self):
        body = handle("GET", "/")[2]
        for project in profile.projects:
            self.assertIn(project["name"], body)

    def test_unknown_page_says_so(self):
        status, _, body = handle("GET", "/nothing-here")
        self.assertEqual(status, 404)
        self.assertIn("doesn't exist", body)

    def test_only_files_in_the_static_folder_are_sent(self):
        self.assertEqual(handle("GET", "/static/../app.py")[0], 404)

    def test_every_picture_on_the_page_exists(self):
        body = handle("GET", "/")[2]
        for address in re.findall(r'src="([^"]+)"', body):
            self.assertEqual(handle("GET", address)[0], 200, address)
