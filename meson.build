# SPDX-License-Identifier: GPL-3.0-or-later
project('vertirec',
  version: '1.0.1',
  meson_version: '>= 0.62.0',
  license: 'GPL-3.0-or-later',
)

app_id = 'com.siperal.VertiRec'
gnome = import('gnome')
python = import('python').find_installation('python3')

datadir = get_option('prefix') / get_option('datadir')
pkgdatadir = datadir / 'vertirec'

install_subdir('vertirec',
  install_dir: pkgdatadir,
  exclude_directories: ['__pycache__'],
)

conf = configuration_data()
conf.set('pkgdatadir', pkgdatadir)
conf.set('PYTHON', python.full_path())
configure_file(
  input: 'bin/vertirec.in',
  output: 'vertirec',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)

desktop_file = files('data' / app_id + '.desktop')
metainfo_file = files('data' / app_id + '.metainfo.xml')
install_data(desktop_file, install_dir: datadir / 'applications')
install_data(metainfo_file, install_dir: datadir / 'metainfo')
install_data('data/icons/hicolor/scalable/apps' / app_id + '.svg',
  install_dir: datadir / 'icons/hicolor/scalable/apps')
install_data('data/icons/hicolor/symbolic/apps' / app_id + '-symbolic.svg',
  install_dir: datadir / 'icons/hicolor/symbolic/apps')

if get_option('shell_extension')
  install_subdir('extension/vertirec-clicks@siperal.com',
    install_dir: datadir / 'gnome-shell/extensions')
endif

desktop_validate = find_program('desktop-file-validate', required: false)
if desktop_validate.found()
  test('validate-desktop', desktop_validate, args: [desktop_file])
endif
appstreamcli = find_program('appstreamcli', required: false)
if appstreamcli.found()
  test('validate-metainfo', appstreamcli, args: ['validate', '--no-net', metainfo_file])
endif

gnome.post_install(gtk_update_icon_cache: true, update_desktop_database: true)
