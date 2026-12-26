import importlib.metadata
import importlib.util
import sys
from os import environ
from os.path import exists, join
from pathlib import Path

from Cython.Build import cythonize
from setuptools import Extension, setup

# The packages and the folder each one is in. The name, the version and
# everything else that isn't compiled is in pyproject.toml.
PACKAGES = {
    'kivent_core': 'modules/core',
    'kivent_cymunk': 'modules/cymunk',
    'kivent_maps': 'modules/maps',
    'kivent_particles': 'modules/particles',
    'kivent_projectiles': 'modules/projectiles',
}
# These include Chipmunk's headers, which are in Cymunk. The others include
# Kivy's.
PHYSICS = ('kivent_cymunk', 'kivent_projectiles')


def package_folder(name: str) -> str:
    # Found without importing it. In a cross build the package is only here
    # for its headers and Cython declarations, and may not load on this machine.
    spec = importlib.util.find_spec(name)
    if spec is None or not spec.submodule_search_locations:
        sys.exit(f'{name} has to be installed to build KivEnt')
    return next(iter(spec.submodule_search_locations))


def kivy_includes() -> list[str]:
    # The same folders as kivy.get_includes().
    root = package_folder('kivy')
    return [
        join(root, 'graphics'),
        join(root, 'tools', 'gles_compat'),
        join(root, 'include'),
    ]


def glew_includes() -> list[str]:
    # On Windows Kivy's OpenGL header includes GLEW's, which comes from
    # kivy_deps.glew_dev.
    try:
        files = importlib.metadata.files('kivy_deps.glew_dev') or []
    except importlib.metadata.PackageNotFoundError:
        return []
    return [
        str(Path(file.locate()).resolve().parents[1])
        for file in files
        if file.name == 'glew.h'
    ]


platform = sys.platform

# Nothing here calls OpenGL directly: every call goes through the function
# table in kivy.graphics.cgl. So only the headers are needed, and no OpenGL
# library is linked. The older toolchains below keep what they always used.
libraries: list[str] = []
extra_compile_args: list[str] = []
extra_link_args: list[str] = []
global_include_dirs: list[str] = []
library_dirs: list[str] = []

if environ.get('NDKPLATFORM') and environ.get('LIBLINK'):
    # python-for-android
    platform = 'android'
    libraries = ['GLESv2']
elif environ.get('KIVYIOSROOT'):
    # kivy-ios
    platform = 'ios'
    libraries = ['GLESv2']
    sysroot = environ.get('IOSSDKROOT') or environ['SDKROOT']
    global_include_dirs = [sysroot]
    extra_compile_args = ['-isysroot', sysroot]
    extra_link_args = ['-isysroot', sysroot, '-framework', 'OpenGLES']
elif platform in ('android', 'ios'):
    # A cross build, as cibuildwheel does. The compiler it sets up already
    # targets the device, and its SDK has the OpenGL ES headers.
    pass
elif exists('/opt/vc/include/bcm_host.h'):
    platform = 'rpi'
    global_include_dirs = [
        '/opt/vc/include',
        '/opt/vc/include/interface/vcos/pthreads',
        '/opt/vc/include/interface/vmcs_host/linux',
    ]
    library_dirs = ['/opt/vc/lib']
    libraries = ['bcm_host', 'EGL', 'GLESv2']
elif exists('/usr/lib/arm-linux-gnueabihf/libMali.so'):
    platform = 'mali'
    global_include_dirs = ['/usr/include']
    library_dirs = ['/usr/lib/arm-linux-gnueabihf']
    libraries = ['GLESv2']
elif platform == 'win32':
    global_include_dirs = glew_includes()
elif platform.startswith('freebsd'):
    localbase = environ.get('LOCALBASE', '/usr/local')
    global_include_dirs = [join(localbase, 'include')]
    extra_link_args = ['-L', join(localbase, 'lib')]
elif platform.startswith('openbsd'):
    global_include_dirs = ['/usr/X11R6/include']
    extra_link_args = ['-L', '/usr/X11R6/lib']


def build_extensions() -> list[Extension]:
    # Every .pyx file is an extension, named after where it is in its package.
    extensions = []
    for package, folder in PACKAGES.items():
        if package in PHYSICS:
            include_dirs = global_include_dirs + [package_folder('cymunk')]
        else:
            include_dirs = global_include_dirs + kivy_includes()
        for source in sorted(Path(folder, package).rglob('*.pyx')):
            name = '.'.join(source.relative_to(folder).with_suffix('').parts)
            extensions.append(Extension(
                name,
                [source.as_posix()],
                include_dirs=include_dirs,
                extra_compile_args=['-std=gnu99', '-ffast-math']
                + extra_compile_args,
                libraries=libraries,
                extra_link_args=extra_link_args,
                library_dirs=library_dirs,
            ))
    directives: dict[str, object] = {'language_level': '3'}
    if environ.get('READTHEDOCS') == 'True':
        directives['embedsignature'] = True
    return cythonize(
        extensions,
        # The packages' Cython declarations of each other.
        include_path=list(PACKAGES.values()),
        compiler_directives=directives,
    )


setup(ext_modules=build_extensions())
