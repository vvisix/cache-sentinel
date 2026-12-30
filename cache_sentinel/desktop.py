"""Desktop toasts using the Windows Runtime ABI, available on Windows 10 and 11."""
import ctypes as ct
from contextlib import ExitStack
from html import escape
from pathlib import Path
import sys
from uuid import UUID

PTR = ct.c_void_p
OUT = ct.POINTER(PTR)
# IIDs from Windows SDK Windows.UI.Notifications and Windows.Data.Xml.Dom.
MANAGER = "50ac103f-d235-4598-bbef-98fe4d1a3ad4"
DOCUMENT_IO = "6cd0e74e-ee65-4489-9ebf-ca43e87ba637"
FACTORY = "04124b20-82c6-4229-b109-fd9ed4662b53"


def call(obj, slot, types, *args):
    table = ct.cast(obj, ct.POINTER(OUT)).contents
    method = ct.WINFUNCTYPE(ct.HRESULT, PTR, *types)(table[slot])
    method(obj, *args)


def release(obj):
    table = ct.cast(obj, ct.POINTER(OUT)).contents
    ct.WINFUNCTYPE(ct.c_ulong, PTR)(table[2])(obj)


def toast(message, *, preview=False):
    """Create the actual toast in preview mode without submitting it."""
    folder = Path(sys.executable).parent
    try:
        app_id = (folder / "identity.txt").read_text(encoding="ascii").strip()
        api = ct.OleDLL("combase.dll")
        api.RoInitialize(1)
        with ExitStack() as stack:
            stack.callback(api.RoUninitialize)

            def hstring(text):
                value = PTR()
                api.WindowsCreateString(ct.c_wchar_p(text), len(text.encode("utf-16-le"))//2, ct.byref(value))
                stack.callback(api.WindowsDeleteString, value)
                return value

            def factory(name, iid):
                value = PTR()
                api.RoGetActivationFactory(hstring(name), UUID(iid).bytes_le, ct.byref(value))
                stack.callback(release, value)
                return value

            def create(obj, slot, arg):
                result = PTR()
                call(obj, slot, (PTR, OUT), arg, ct.byref(result))
                stack.callback(release, result)
                return result

            # IInspectable occupies slots 0..5. QueryInterface is slot 0.
            doc = PTR()
            api.RoActivateInstance(hstring("Windows.Data.Xml.Dom.XmlDocument"), ct.byref(doc))
            stack.callback(release, doc)
            loader = create(doc, 0, UUID(DOCUMENT_IO).bytes_le)
            icon = (folder / "logo.png").as_uri()
            xml = ('<toast><visual><binding template="ToastGeneric">'
                   '<text>Cache Sentinel</text><text>' + escape(message) + '</text>'
                   '<image placement="appLogoOverride" src="' + escape(icon) + '"/>'
                   '</binding></visual></toast>')
            call(loader, 6, (PTR,), hstring(xml))
            builder = factory("Windows.UI.Notifications.ToastNotification", FACTORY)
            notification = create(builder, 6, doc)
            if preview:
                return "prepared"
            manager = factory("Windows.UI.Notifications.ToastNotificationManager", MANAGER)
            notifier = create(manager, 7, hstring(app_id))
            # Some unpackaged apps have no per-app notification preference before first use.
            try:
                setting = ct.c_int()
                call(notifier, 8, (ct.POINTER(ct.c_int),), ct.byref(setting))
                if setting.value:
                    return "disabled"
            except OSError as exc:
                if exc.winerror != -2147023728:  # HRESULT_FROM_WIN32(ERROR_NOT_FOUND)
                    raise
            call(notifier, 6, (PTR,), notification)
            return "submitted"
    except (ValueError, OSError, RuntimeError):
        return "failed"
