#!/usr/bin/env python3
"""Rebuild the runtime's GStreamer libav plugin (lib/gstreamer-1.0/libgstlibav.dylib) with patches/gst-libav.

MetalSharp Wine's releases ship gst-libav 1.26.7 prebuilt. Its video decoder calls g_error() (an abort) when a
direct-rendering buffer's video meta differs from the output size, which Wine's winegstreamer pools cause (Minecraft
Dungeons' inventory video, BedrockOnMacOS issue #35). This builds the same gst-libav against the release's own
libraries, with the patches applied, and writes it where build-blockintosh-wine.py picks it up:
WORK/gst-libav/<arch>/libgstlibav.dylib.

Only the plugin is built. The headers it compiles against come from the matching sources: GLib 2.86.0, GStreamer
and gst-plugins-base 1.26.7 (configured, and only their generated headers built), and FFmpeg 8.0 (arm64 release,
libavcodec 62) or 7.1.2 (x86_64 release, libavcodec 61). It links against the release's dylibs and gets the same
install name, dependency paths and rpaths as the plugin it replaces. Needs meson (pip install meson) and ninja; the
x86_64 build runs meson's checks under Rosetta 2.
"""
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT.parent
GST = '1.26.7'
SOURCES = {
    'glib': ('https://download.gnome.org/sources/glib/2.86/glib-2.86.0.tar.xz',
             'b5739972d737cfb0d6fd1e7f163dfe650e2e03740bb3b8d408e4d1faea580d6d'),
    'gstreamer': (f'https://gstreamer.freedesktop.org/src/gstreamer/gstreamer-{GST}.tar.xz',
                  None),
    'gstbase': (f'https://gstreamer.freedesktop.org/src/gst-plugins-base/gst-plugins-base-{GST}.tar.xz',
                None),
    'gstlibav': (f'https://gstreamer.freedesktop.org/src/gst-libav/gst-libav-{GST}.tar.xz',
                 None),
    'ffmpeg-8.0': ('https://ffmpeg.org/releases/ffmpeg-8.0.tar.xz',
                   'b2751fccb6cc4c77708113cd78b561059b6fa904b24162fa0be2d60273d27b8e'),
    'ffmpeg-7.1.2': ('https://ffmpeg.org/releases/ffmpeg-7.1.2.tar.xz',
                     '089bc60fb59d6aecc5d994ff530fd0dcb3ee39aa55867849a2bbc4e555f9c304'),
}
# libavcodec's major version in the release -> the FFmpeg whose headers match it
FFMPEG = {'62': 'ffmpeg-8.0', '61': 'ffmpeg-7.1.2'}
# Compatibility versions the release's GLib 2.86 and GStreamer 1.26 libraries carry (otool -L)
EXPECT = {'libglib-2.0.0.dylib': '8601.0.0', 'libgstreamer-1.0.0.dylib': '2608.0.0'}
LIBINTL_STUB = '''/* For meson's configure checks only: the release's libintl.8.dylib is GNU gettext's. */
char *gettext (const char *);
char *dgettext (const char *, const char *);
char *dcgettext (const char *, const char *, int);
char *ngettext (const char *, const char *, unsigned long);
char *dngettext (const char *, const char *, const char *, unsigned long);
char *dcngettext (const char *, const char *, const char *, unsigned long, int);
char *textdomain (const char *);
char *bindtextdomain (const char *, const char *);
char *bind_textdomain_codeset (const char *, const char *);
'''
# FFmpeg's configure writes this for both arm64 and x86_64 macOS
AVCONFIG = '''#ifndef AVUTIL_AVCONFIG_H
#define AVUTIL_AVCONFIG_H
#define AV_HAVE_BIGENDIAN 0
#define AV_HAVE_FAST_UNALIGNED 1
#endif /* AVUTIL_AVCONFIG_H */
'''


def arches():
    spec = importlib.util.spec_from_file_location('bw', ROOT / 'scripts/build-blockintosh-wine.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ARCHES


def run(*args, **kw):
    print('+', ' '.join(str(a) for a in args), flush=True)
    return subprocess.run([str(a) for a in args], check=True, **kw)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fetch(name, downloads):
    url, digest = SOURCES[name]
    path = downloads / url.rsplit('/', 1)[1]
    if not path.is_file():
        downloads.mkdir(parents=True, exist_ok=True)
        print('downloading', url, flush=True)
        with urllib.request.urlopen(url) as r, open(str(path) + '.part', 'wb') as f:
            shutil.copyfileobj(r, f)
        os.replace(str(path) + '.part', path)
    if digest is None:  # gstreamer.freedesktop.org publishes <tarball>.sha256sum
        sumfile = path.with_name(path.name + '.sha256sum')
        if not sumfile.is_file():
            with urllib.request.urlopen(url + '.sha256sum') as r:
                sumfile.write_bytes(r.read())
        digest = sumfile.read_text().split()[0]
    if sha(path) != digest:
        raise RuntimeError(f'{path.name}: SHA-256 {sha(path)}, expected {digest}')
    return path


def extract(tarball, into):
    into.mkdir(parents=True, exist_ok=True)
    run('tar', '-xf', tarball, '-C', into)
    return into / tarball.name[:-len('.tar.xz')]


def deps(dylib):
    out = subprocess.run(['otool', '-L', str(dylib)], capture_output=True, text=True, check=True).stdout
    found = []
    for line in out.splitlines()[1:]:
        m = re.match(r'\s+(\S+) \(compatibility version ([\d.]+)', line)
        if m:
            found.append((m.group(1), m.group(2)))
    return found


def install_id(dylib):
    return subprocess.run(['otool', '-D', str(dylib)], capture_output=True, text=True, check=True
                          ).stdout.splitlines()[-1].strip()


def rpaths(dylib):
    out = subprocess.run(['otool', '-l', str(dylib)], capture_output=True, text=True, check=True).stdout
    return re.findall(r'cmd LC_RPATH\n\s+cmdsize \d+\n\s+path (\S+)', out)


def pc(directory, name, version, libs='', cflags='', requires='', variables=None):
    text = ''.join(f'{k}={v}\n' for k, v in (variables or {}).items())
    text += f'Name: {name}\nDescription: {name} (headers for building against the runtime)\nVersion: {version}\n'
    text += f'Requires: {requires}\nLibs: {libs}\nCflags: {cflags}\n'
    (directory / f'{name}.pc').write_text(text)


def main():
    configs = arches()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--arch', choices=sorted(configs), action='append',
                   help='arm64, x86_64 or both (repeat; default both)')
    p.add_argument('--stage', type=Path, action='append', default=[],
                   help="A release's runtime root holding lib/ (default per --arch, as build-blockintosh-wine.py)")
    p.add_argument('--build-dir', type=Path, default=Path(tempfile.gettempdir()) / 'blockintosh-gst-libav',
                   help='Scratch tree; its path must have no spaces (pkg-config flags)')
    p.add_argument('--meson', default=shutil.which('meson') or 'meson')
    args = p.parse_args()
    archs = args.arch or ['arm64', 'x86_64']
    if args.stage and len(args.stage) != len(archs):
        p.error('give one --stage per --arch')
    stages = args.stage or [configs[a]['stage'] for a in archs]
    top = args.build_dir.resolve()
    if ' ' in str(top):
        p.error(f'--build-dir {top} has a space; pkg-config splits flags on it')
    downloads = WORK / 'downloads/gst-libav'
    tarballs = {name: fetch(name, downloads) for name in SOURCES}

    for arch, stage in zip(archs, stages):
        stage = stage.resolve()
        original = stage / 'lib/gstreamer-1.0/libgstlibav.dylib'
        original_deps = deps(original)
        for lib, version in EXPECT.items():
            if (lib, version) not in [(Path(d).name, v) for d, v in original_deps]:
                raise RuntimeError(f'{original} does not link {lib} {version}: is the release still on GLib 2.86 '
                                   f'and GStreamer {GST}?')
        avcodec = next(Path(d).name for d, _ in original_deps if Path(d).name.startswith('libavcodec.'))
        ffmpeg = FFMPEG[avcodec.split('.')[1]]

        b = top / arch
        if b.exists():
            shutil.rmtree(b)
        b.mkdir(parents=True)
        (b / 'stage').symlink_to(stage)  # keeps the release's path (which may have spaces) out of the flags
        lib = b / 'stage/lib'
        src = {name: extract(tarballs[name], b / 'src') for name in ('glib', 'gstreamer', 'gstbase', 'gstlibav', ffmpeg)}
        for patch in sorted((ROOT / 'patches/gst-libav').glob('*.patch')):
            run('patch', '-p1', '-d', src['gstlibav'], '-i', patch)
        (src[ffmpeg] / 'libavutil/avconfig.h').write_text(AVCONFIG)
        stub, pcdir = b / 'stubinc', b / 'pkgconfig'
        stub.mkdir()
        pcdir.mkdir()
        (stub / 'libintl.h').write_text(LIBINTL_STUB)
        env = dict(os.environ, CC=f'cc -arch {arch}', CXX=f'c++ -arch {arch}', CPPFLAGS=f'-I{stub}',
                   CFLAGS='-mmacosx-version-min=15.0', LDFLAGS=f'-L{lib} -mmacosx-version-min=15.0',
                   PKG_CONFIG_PATH=str(pcdir), PKG_CONFIG_LIBDIR=str(pcdir))
        meson = [args.meson, 'setup', '--wrap-mode=nodownload', '--buildtype=release']

        def generate(name, options, headers):
            run(*meson, b / f'build-{name}', src[name], *options, env=env)
            run('ninja', '-C', b / f'build-{name}', *headers, env=env)
            return b / f'build-{name}'

        version_vars = {'prefix': stage, 'libdir': lib}
        pc(pcdir, 'libpcre2-8', '10.46', f'-L{lib} -lpcre2-8')
        pc(pcdir, 'libffi', '3.5.2', f'-L{lib} -lffi')
        g = generate('glib', ['-Dtests=false', '-Dintrospection=disabled', '-Dman-pages=disabled',
                              '-Ddocumentation=false', '-Dnls=disabled', '-Dlibelf=disabled', '-Dsysprof=disabled',
                              '-Dselinux=disabled', '-Dxattr=false'],
                     ['glib/gversionmacros.h', 'glib/glib-visibility.h', 'gobject/gobject-visibility.h',
                      'gobject/glib-enumtypes.h', 'gmodule/gmodule-visibility.h', 'gio/gio-visibility.h',
                      'gio/gioenumtypes.h'])
        gs = src['glib']
        tools = dict(version_vars, giomoduledir=lib / 'gio/modules', glib_mkenums=g / 'gobject/glib-mkenums',
                     glib_genmarshal=g / 'gobject/glib-genmarshal', glib_compile_resources='/usr/bin/false',
                     gobject_query='/usr/bin/false')
        pc(pcdir, 'glib-2.0', '2.86.0', f'-L{lib} -lglib-2.0 -lintl',
           f'-I{gs} -I{gs}/glib -I{gs}/gmodule -I{g} -I{g}/glib -I{g}/gmodule', variables=tools)
        for name, link, req in (('gobject-2.0', 'gobject-2.0', 'glib-2.0'), ('gmodule-2.0', 'gmodule-2.0', 'glib-2.0'),
                                ('gmodule-no-export-2.0', 'gmodule-2.0', 'glib-2.0'),
                                ('gthread-2.0', 'gthread-2.0', 'glib-2.0'), ('gio-2.0', 'gio-2.0', 'gobject-2.0')):
            pc(pcdir, name, '2.86.0', f'-L{lib} -l{link}', requires=req, variables=tools)
        pc(pcdir, 'gio-unix-2.0', '2.86.0', cflags=f'-I{gs}/gio', requires='gio-2.0', variables=tools)

        g = generate('gstreamer', ['-Dgst_parse=false', '-Dtests=disabled', '-Dexamples=disabled',
                                   '-Dintrospection=disabled', '-Ddoc=disabled', '-Dbenchmarks=disabled',
                                   '-Dlibunwind=disabled', '-Dlibdw=disabled', '-Dbash-completion=disabled',
                                   '-Dptp-helper=disabled', '-Dnls=disabled', '-Dtools=disabled'],
                     ['gst/gstenumtypes.h'])
        gs = src['gstreamer']
        gst_vars = dict(version_vars, pluginsdir=lib / 'gstreamer-1.0', toolsdir=stage / 'bin', libexecdir=stage / 'libexec')
        pc(pcdir, 'gstreamer-1.0', GST, f'-L{lib} -lgstreamer-1.0', f'-I{gs} -I{gs}/libs -I{g} -I{g}/libs',
           'glib-2.0 gobject-2.0 gmodule-2.0', gst_vars)
        for name, link in (('base', 'gstbase'), ('controller', 'gstcontroller'), ('net', 'gstnet'),
                           ('check', 'gstcheck')):
            pc(pcdir, f'gstreamer-{name}-1.0', GST, f'-L{lib} -l{link}-1.0', requires='gstreamer-1.0',
               variables=gst_vars)

        g = generate('gstbase', ['-Dauto_features=disabled', '-Dtests=disabled', '-Dexamples=disabled',
                                 '-Dintrospection=disabled', '-Ddoc=disabled', '-Dorc=disabled', '-Dgl=disabled',
                                 '-Dnls=disabled', '-Dtools=disabled'],
                     ['gst-libs/gst/tag/tag-enumtypes.h', 'gst-libs/gst/video/video-enumtypes.h',
                      'gst-libs/gst/audio/audio-enumtypes.h', 'gst-libs/gst/pbutils/pbutils-enumtypes.h'])
        pc(pcdir, 'gstreamer-tag-1.0', GST, f'-L{lib} -lgsttag-1.0', f'-I{src["gstbase"]}/gst-libs -I{g}/gst-libs',
           'gstreamer-base-1.0', gst_vars)
        for name, req in (('video', 'gstreamer-base-1.0 gstreamer-tag-1.0'),
                          ('audio', 'gstreamer-base-1.0 gstreamer-tag-1.0'),
                          ('pbutils', 'gstreamer-video-1.0 gstreamer-audio-1.0')):
            pc(pcdir, f'gstreamer-{name}-1.0', GST, f'-L{lib} -lgst{name}-1.0', requires=req, variables=gst_vars)

        fs = src[ffmpeg]
        for name in ('avcodec', 'avfilter', 'avformat', 'avutil'):
            header = '\n'.join((fs / f'lib{name}' / v).read_text() for v in ('version.h', 'version_major.h')
                               if (fs / f'lib{name}' / v).is_file())
            parts = [re.search(rf'#define LIB{name.upper()}_VERSION_{k}\s+(\d+)', header).group(1)
                     for k in ('MAJOR', 'MINOR', 'MICRO')]
            pc(pcdir, f'lib{name}', '.'.join(parts), f'-L{lib} -l{name}', f'-I{fs}', variables=version_vars)

        out = b / 'build-gstlibav'
        run(*meson, out, src['gstlibav'], '-Ddoc=disabled', '-Dtests=disabled', env=env)
        run('ninja', '-C', out, 'ext/libav/libgstlibav.dylib', env=env)
        built = out / 'ext/libav/libgstlibav.dylib'

        # The load commands of the plugin it replaces: install name, each dependency's path, rpaths
        by_name = {Path(d).name: d for d, _ in original_deps}
        changes = []
        for dep, _ in deps(built):
            want = by_name.get(Path(dep).name)
            if want is None:
                raise RuntimeError(f'{built} links {dep}, which {original} does not')
            if want != dep:
                changes += ['-change', dep, want]
        for path in rpaths(built):
            changes += ['-delete_rpath', path]
        for path in rpaths(original):
            changes += ['-add_rpath', path]
        run('install_name_tool', '-id', install_id(original), *changes, built, stderr=subprocess.DEVNULL)
        run('codesign', '-f', '-s', '-', built, stderr=subprocess.DEVNULL)  # the app build signs it for real
        if [d for d, _ in deps(built)] != [d for d, _ in original_deps] or rpaths(built) != rpaths(original):
            raise RuntimeError(f'{built} load commands differ from {original}')
        if b'video meta uses %dx%d instead of %dx%d' in built.read_bytes():
            raise RuntimeError(f'{built} still has the g_error')

        dest = WORK / 'gst-libav' / arch / 'libgstlibav.dylib'
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(built, dest)
        print(f'{arch}: {dest}\n  sha256 {sha(dest)} (replaces {sha(original)})')


if __name__ == '__main__':
    main()
