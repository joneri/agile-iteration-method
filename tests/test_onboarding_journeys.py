"""Public onboarding: the first route works for a real project, without AIM UI."""
from html.parser import HTMLParser
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = {}
        self.links = []
        self.stack = []
        self.feed((ROOT / path).read_text())

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids[attrs['id']] = []
        if tag == 'a':
            self.links.append(attrs.get('href', ''))
        if tag not in {'meta', 'link', 'img', 'br', 'input', 'source', 'track', 'hr', 'wbr'}:
            self.stack.append((tag, attrs.get('id')))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        for _, name in self.stack:
            if name:
                self.ids[name].append(data)

    def content(self, name):
        return ' '.join(self.ids[name])


class OnboardingJourneys(unittest.TestCase):
    def test_desktop_first_and_real_score_example(self):
        home = Page('index.html')
        setup = home.content('start')
        self.assertLess(setup.index('Desktop chat'), setup.index('Terminal'))
        self.assertLess(list(home.ids).index('agent-install'), list(home.ids).index('terminal-install'))
        school = Page('school.html')
        for label in ('Claude Code Desktop', 'Codex Desktop'):
            self.assertIn(label, setup)
            self.assertIn(label, school.content('desktop-setup'))
        for skill in ('score-layout', 'score-review'):
            path = 'skills/' + skill + '.md'
            self.assertIn(path, home.content('score-bindings'))
            self.assertIn(path, (ROOT / 'examples/score-cue/after.yaml').read_text())
            self.assertTrue((ROOT / 'examples/score-cue' / path).is_file())
        for page in ('index', 'pace'):
            link = 'github-pages/assets/score-cue/' + page + '.html'
            self.assertIn(link, home.links)
            self.assertIn(link, school.links)
            self.assertTrue((ROOT / link).is_file())

    def test_outcome_before_optional_controls_and_practice(self):
        home, school = Page('index.html'), Page('school.html')
        method = home.content('method')
        for term in ('What you type', 'What AIM does automatically', 'What you can try', 'Call Alex', 'publication'):
            self.assertIn(term, method)
        for term in ('Choose a model', 'One focused change', 'Ask for the whole result'):
            self.assertNotIn(term, method)
        for target in ('project-byob', 'project-budget', 'build-project', 'improve-project'):
            self.assertIn('school.html#' + target, home.links)
        self.assertIn('review', school.content('project-budget'))
        self.assertIn('pickup', school.content('project-improve'))
        self.assertIn('SEK 7', school.content('improve-project'))
        self.assertIn('simulated', school.content('maker'))
        self.assertNotIn('birthday invitation', home.content('get-started'))
        readme = (ROOT / 'README.md').read_text()
        for target in ('build-project', 'improve-project', 'project-budget', 'project-byob'):
            self.assertIn('school.html#' + target, readme)
        self.assertNotIn('Make a birthday invitation in AIM School', readme)

    def test_home_has_two_explicit_entry_paths(self):
        home = Page('index.html')
        for anchor in ('improve-project', 'build-project'):
            self.assertIn('school.html#' + anchor, home.links)
        self.assertIn('BYOB', home.content('journey-choices'))

    def test_real_project_tracks_have_a_first_action_and_observable_result(self):
        school = Page('school.html')
        for route in ('improve-project', 'build-project'):
            body = school.content(route)
            self.assertIn('/aim start', body)
            self.assertIn('Try it:', body)
            self.assertIn('Accept', body)
            self.assertNotIn('/aim ui', body)
        self.assertIn('/aim discuss', school.content('improve-project'))
        self.assertIn('empty folder', school.content('build-project'))

    def test_byob_teaches_connection_without_promising_arbitrary_writes(self):
        school = Page('school.html')
        body = school.content('project-byob')
        for text in ('GitHub Issues', 'Trello', 'Jira', 'read-only', 'pending', 'does not approve'):
            self.assertIn(text, body)
        self.assertIn('project-byob', school.ids)

    def test_role_is_job_not_specialty(self):
        school = Page('school.html')
        body = school.content('project-roles')
        for text in ('Product Owner', 'Technical Delivery Owner', 'Developer', 'Reviewer', 'Unity', 'web', 'available skills'):
            self.assertIn(text, body)

    def test_feature_check_comes_with_answers(self):
        school = Page('school.html')
        body = school.content('check-understanding')
        for concept in ('Direct', 'Native', 'Ship', 'Loop', 'Strict/Auto', 'Unity', 'Jira', 'reflect', 'status', 'approvals'):
            self.assertIn(concept, body)
        self.assertIn('Where do I type?', school.content('real-projects'))

    def test_djmelo_case_describes_real_builder_without_claiming_unproven_publish(self):
        home = Page('index.html')
        story = home.content('djmelo-kanban')
        for phrase in ('Kanban board', 'independently review', 'owner accepts', 'still to be demonstrated', 'Not a live card'):
            self.assertIn(phrase, story)
        self.assertIn('school.html#project-byob', home.links)


if __name__ == '__main__':
    unittest.main()
