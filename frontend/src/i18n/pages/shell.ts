// The parts around every page (App, the help-now band, the close button of dialogs and sheets).
import { area } from "@/i18n/page"

export const shell = area("shell", {
  close: "Close",
}, {
  loading: "Loading PreventVital",
  unavailable: "PreventVital is unavailable right now. In an emergency call 112. For mental-health support call Tele-MANAS on 14416.",
  helpRegion: "Help now",
  needHelp: "Need help now?",
  notExplain: "You do not have to explain it here.",
  call112: "Call 112",
  teleManas: "Tele-MANAS 14416",
  offline: "No connection. Other pages open again when you are online.",
  offlineHelp: "Phone calls may still work. Emergency: {call}. Mental health support: {manas}.",
})
