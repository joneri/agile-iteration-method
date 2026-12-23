"""Build the local 5.4 preview without changing the published version or installed skill."""
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_public_skill as skill

VERSION = '5.4.0-rc.6'


def build():
    output = ROOT / 'output'
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)
        for directory in ('adapters', 'aim-ui', 'docs', 'examples', 'install', 'schemas', 'scripts'):
            shutil.copytree(ROOT / directory, source / directory,
                            ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        (source / 'VERSION').write_text(VERSION + '\n')
        rendered = skill.render_package(source)
        skill.write_package(source, rendered)
        skill.validate_committed_package(source)
        folder = Path(tempfile.mkdtemp(prefix=f'aim-{VERSION}-', dir=output))
        package = folder / 'agile-iteration-method'
        shutil.copytree(source / skill.PACKAGE_RELATIVE_PATH, package)
        archive = folder / f'aim-{VERSION}.zip'
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as bundle:
            for name, content in sorted(rendered.items()):
                bundle.writestr((Path(package.name) / name).as_posix(), content)
        print(folder)


if __name__ == '__main__':
    build()
