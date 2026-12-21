# Third-party notices

OpenMobileController’s own source is licensed under [LGPLv3](LICENSE), which
incorporates [GPLv3](COPYING.GPL). Third-party components keep their own terms.

## Desktop packages

The source checkout and portable Python archives use your Python installation.
Native builds use [PyInstaller](https://pyinstaller.org/en/stable/license.html)
to bundle an unmodified Python runtime, selected standard library modules
and supporting libraries. The following notices travel with the build.
The exact set of libraries depends on the platform.

| Component | License text | Upstream |
| --- | --- | --- |
| CPython 3.12 | [Python license and history](licenses/Python.txt) | [Python](https://github.com/python/cpython/blob/3.12/LICENSE) |
| Tcl and Tk 8.6 | [Tcl](licenses/Tcl.txt), [Tk](licenses/Tk.txt) | [Tcl](https://github.com/tcltk/tcl/blob/core-8-6-branch/license.terms), [Tk](https://github.com/tcltk/tk/blob/core-8-6-branch/license.terms) |
| OpenSSL 3, including libcrypto | [Apache 2.0](licenses/OpenSSL.txt) | [OpenSSL Project](https://github.com/openssl/openssl/blob/openssl-3.0/LICENSE.txt) |
| python-evdev 1.9.2 on Linux | [BSD 3-Clause](licenses/evdev.txt) | [Georgi Valkov](https://github.com/gvalkov/python-evdev/blob/v1.9.2/LICENSE) |
| Expat | [MIT](licenses/Expat.txt) | [libexpat](https://github.com/libexpat/libexpat/blob/R_2_7_1/expat/COPYING) |
| libffi | [MIT](licenses/libffi.txt) | [libffi](https://github.com/libffi/libffi/blob/v3.4.4/LICENSE) |
| libmpdec | [BSD 2-Clause](licenses/libmpdec.txt) | [CPython decimal module](https://github.com/python/cpython/blob/3.12/Modules/_decimal/libmpdec/mpdecimal.c) |
| bzip2 | [bzip2 license](licenses/bzip2.txt) | [bzip2 1.0.8](https://sourceware.org/pub/bzip2/) |
| liblzma | [XZ Utils licensing](licenses/xz.txt) | [XZ Utils](https://github.com/tukaani-project/xz/blob/v5.4.7/COPYING) |
| zlib | [zlib license](licenses/zlib.txt) | [zlib](https://github.com/madler/zlib/blob/v1.3.1/LICENSE) |

Linux packages also include the distribution copyright files for bundled
system libraries in `licenses/linux/`. See the package inventory there for
versions. Windows builds may contain Microsoft runtime DLLs. Their
[redistribution terms](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files)
apply separately. Verify those rights before distributing a Windows binary.

## Tablet filters

Thanks to the authors of these [OpenTabletDriver plugins](https://opentabletdriver.net/Plugins):

- [Temporal Resampler](https://github.com/shmkle/TemporalResampler) by shmkle
- [Radial Follow Smoothing](https://github.com/AbstractQbit/AbstractOTDPlugins/tree/master/RadialFollow) by AbstractQbit

The display rectangle editor follows [OpenTabletDriver’s](https://github.com/OpenTabletDriver/OpenTabletDriver)
convention of measuring offsets to the center. OpenMobileController implements
the editor and filters independently in Python. No driver or plugin code is included.

## Separate software and artwork

The USB helper (`iproxy`), vJoy, MIDI loopback drivers and games are installed
separately. Air Bar uses the [Brokenithm input layout](https://github.com/tindy2013/Brokenithm-Android-Server/blob/master/src/struct.h)
for interoperability. The desktop app does not ship that server.

The [Ko-fi button](https://help.ko-fi.com/hc/en-us/articles/360011282254-Ko-fi-logos-buttons-stickers-and-shareables)
in the README is Ko-fi branding. The project license does not grant rights to
third-party logos or trademarks.
