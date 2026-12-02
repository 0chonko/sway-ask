#include <linux/input-event-codes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <wayland-client.h>
#include <xkbcommon/xkbcommon.h>
#include "fake-input.h"
#include "virtual-keyboard.h"

static struct wl_seat *seat;
static struct zwp_virtual_keyboard_manager_v1 *manager;
static struct zwp_virtual_keyboard_v1 *keyboard;
static struct org_kde_kwin_fake_input *fake;

static void global(void *data, struct wl_registry *registry, uint32_t name,
                   const char *interface, uint32_t version)
{
    if (!strcmp(interface, "wl_seat"))
        seat = wl_registry_bind(registry, name, &wl_seat_interface, 1);
    if (!strcmp(interface, "zwp_virtual_keyboard_manager_v1"))
        manager = wl_registry_bind(registry, name, &zwp_virtual_keyboard_manager_v1_interface, 1);
    if (!strcmp(interface, "org_kde_kwin_fake_input") && version >= 4)
        fake = wl_registry_bind(registry, name, &org_kde_kwin_fake_input_interface, 4);
}

static void removed(void *data, struct wl_registry *registry, uint32_t name) {}

static void key(uint32_t code, uint32_t pressed)
{
    if (keyboard) {
        struct timespec now;
        clock_gettime(CLOCK_MONOTONIC, &now);
        zwp_virtual_keyboard_v1_key(keyboard, now.tv_sec * 1000 + now.tv_nsec / 1000000,
                                    code, pressed);
    } else {
        org_kde_kwin_fake_input_keyboard_key(fake, code, pressed);
    }
}

int main(int argc, char **argv)
{
    struct wl_display *display = wl_display_connect(NULL);
    if (!display || argc != 2)
        return 1;
    struct wl_registry *registry = wl_display_get_registry(display);
    const struct wl_registry_listener listener = {global, removed};
    wl_registry_add_listener(registry, &listener, NULL);
    wl_display_roundtrip(display);

    uint32_t mods = 0;
    if (fake) {
        org_kde_kwin_fake_input_authenticate(fake, "Sway Ask UI tests", "Send test keys");
    } else if (seat && manager) {
        keyboard = zwp_virtual_keyboard_manager_v1_create_virtual_keyboard(manager, seat);
        struct xkb_context *context = xkb_context_new(XKB_CONTEXT_NO_FLAGS);
        const struct xkb_rule_names rules = {.layout = "us"};
        struct xkb_keymap *map = xkb_keymap_new_from_names(context, &rules, XKB_KEYMAP_COMPILE_NO_FLAGS);
        if (!map)
            return 1;
        char *text = xkb_keymap_get_as_string(map, XKB_KEYMAP_FORMAT_TEXT_V1);
        size_t size = strlen(text) + 1;
        FILE *file = tmpfile();
        if (!file || fwrite(text, 1, size, file) != size || fflush(file))
            return 1;
        zwp_virtual_keyboard_v1_keymap(keyboard, 1, fileno(file), size);
        mods = (1u << xkb_keymap_mod_get_index(map, XKB_MOD_NAME_LOGO)) |
               (1u << xkb_keymap_mod_get_index(map, XKB_MOD_NAME_SHIFT));
        fclose(file);
        free(text);
        xkb_keymap_unref(map);
        xkb_context_unref(context);
    } else {
        fputs("No supported Wayland keyboard injection protocol\n", stderr);
        return 1;
    }

    if (wl_display_roundtrip(display) < 0)
        return 1;
    if (!strcmp(argv[1], "hotkey")) {
        if (keyboard)
            zwp_virtual_keyboard_v1_modifiers(keyboard, mods, 0, 0, 0);
        key(KEY_LEFTMETA, 1);
        key(KEY_LEFTSHIFT, 1);
        key(KEY_A, 1);
        key(KEY_A, 0);
        key(KEY_LEFTSHIFT, 0);
        key(KEY_LEFTMETA, 0);
        if (keyboard)
            zwp_virtual_keyboard_v1_modifiers(keyboard, 0, 0, 0, 0);
    } else if (!strcmp(argv[1], "prompt")) {
        const uint32_t keys[] = {KEY_H, KEY_E, KEY_L, KEY_L, KEY_O, KEY_ENTER};
        for (size_t i = 0; i < sizeof(keys) / sizeof(*keys); i++) {
            key(keys[i], 1);
            key(keys[i], 0);
        }
    } else {
        return 1;
    }
    int result = wl_display_roundtrip(display);
    usleep(50000);
    wl_display_disconnect(display);
    return result < 0;
}
