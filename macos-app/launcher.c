/*
 * VoiceOver Stremio.app launcher: runs `python -m voiceover menubar` inside this process,
 * so the menu bar icon belongs to the app bundle (name, bundle id, LSUIElement) instead of
 * an anonymous `python3` process that recent macOS may hide from the menu bar.
 *
 * VENV_PYTHON (the uv tool venv's python) is baked in at build time by scripts/make-app.sh,
 * and libpython is linked with an rpath to the same interpreter.
 */
#include <Python.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#ifndef VENV_PYTHON
#error "VENV_PYTHON must be defined"
#endif

int main(int argc, char **argv) {
    (void)argc;
    (void)argv;
    if (access(VENV_PYTHON, X_OK) != 0) {
        system("/usr/bin/osascript -e 'display alert \"VoiceOver Stremio\" message "
               "\"Không tìm thấy chương trình phụ. Hãy chạy lại scripts/install.sh.\"' >/dev/null 2>&1");
        return 1;
    }
    PyStatus status;
    PyConfig config;
    PyConfig_InitPythonConfig(&config);
    /* The venv's python as program name: getpath finds pyvenv.cfg and its site-packages. */
    status = PyConfig_SetBytesString(&config, &config.program_name, VENV_PYTHON);
    if (PyStatus_Exception(status)) goto fail;
    status = PyConfig_SetBytesString(&config, &config.executable, VENV_PYTHON);
    if (PyStatus_Exception(status)) goto fail;
    char *args[] = {VENV_PYTHON, "-m", "voiceover", "menubar", NULL};
    status = PyConfig_SetBytesArgv(&config, 4, args);
    if (PyStatus_Exception(status)) goto fail;
    status = Py_InitializeFromConfig(&config);
    if (PyStatus_Exception(status)) goto fail;
    PyConfig_Clear(&config);
    return Py_RunMain();

fail:
    PyConfig_Clear(&config);
    Py_ExitStatusException(status);
}
