from os.path import join

from SCons.Script import Import

Import("env")
board = env.BoardConfig()
base = join(env.PioPlatform().get_dir(), "hardware", "micropetal", "py32")
core_name = board.get("build.core", "micropetal")
variant_name = board.get("build.variant", "micropetal_uno")
board_define = "ARDUINO_" + board.get("build.board", "MICROPETAL_UNO_R1")
f_cpu = str(board.get("build.f_cpu", "8000000L")).strip()
hse_value = str(board.get("build.hse_value", "8000000")).strip()
core = join(base, "cores", core_name)
variant = join(base, "variants", variant_name)
ldscript = board.get("build.ldscript", join(variant, "linker.ld"))
env.Append(
    CCFLAGS=[
        "-mcpu=cortex-m0plus",
        "-mthumb",
        "-Os",
        "-g",
        "-ffunction-sections",
        "-fdata-sections",
    ],
    CFLAGS=["-std=gnu11"],
    CXXFLAGS=[
        "-std=gnu++17",
        "-fno-exceptions",
        "-fno-rtti",
        "-fno-threadsafe-statics",
    ],
    ASFLAGS=["-mcpu=cortex-m0plus", "-mthumb"],
    CPPDEFINES=[
        "PY32F071xB",
        "USE_HAL_DRIVER",
        ("F_CPU", f_cpu),
        ("HSE_VALUE", hse_value),
        ("ARDUINO", 10819),
        "ARDUINO_ARCH_PY32",
        board_define,
    ],
    CPPPATH=[
        core,
        variant,
        join(core, "cmsis"),
        join(core, "device"),
        join(core, "hal"),
    ],
    LINKFLAGS=[
        "-mcpu=cortex-m0plus",
        "-mthumb",
        "-nostartfiles",
        "--specs=nano.specs",
        "--specs=nosys.specs",
        "-Wl,--gc-sections",
        "-T" + ldscript,
    ],
    LIBS=["m", "c", "stdc++", "supc++"],
    LIBSOURCE_DIRS=[join(base, "libraries")],
)
env.Append(LIBS=[env.BuildLibrary(join("$BUILD_DIR", "micropetal"), core)])
