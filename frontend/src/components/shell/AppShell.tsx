import * as React from "react"
import { forgetTests } from "@/lib/trendPrefs"
import { ChevronRight, LogOut, Menu, Monitor, Moon, Languages, MoreHorizontal, PanelLeftClose, PanelLeftOpen, Phone, Sun,
  Type, UserRound } from "lucide-react"
import { useQueryClient } from "@tanstack/react-query"
import { Logo } from "@/brand/Logo"
import { HelpNow } from "@/components/HelpNow"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuRadioGroup,
  DropdownMenuCheckboxItem, DropdownMenuRadioItem, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { api, resetCsrf } from "@/lib/api"
import { LANGUAGES, allowedLanguages, type Lang, useI18n, useLabel } from "@/lib/i18n"
import { usePrefs } from "@/lib/prefs"
import { type Theme, useTheme } from "@/lib/theme"
import type { User } from "@/lib/types"
import { cn } from "@/lib/utils"
import { groupsFor, itemFor, mobileFor, type NavItem } from "./nav"

const COLLAPSE_KEY = "pv-sidebar-collapsed"

function NavLink({ item, active, collapsed, dense, onNavigate }: {
  item: NavItem; active: boolean; collapsed?: boolean; dense?: boolean; onNavigate?: () => void
}) {
  const Icon = item.icon
  const label = useLabel()(`nav.${item.key}`, item.label)
  const link = (
    <a href={item.href} onClick={onNavigate} aria-current={active ? "page" : undefined}
      className={cn("flex shrink-0 items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors",
        dense ? "min-h-9 pointer-coarse:min-h-11" : "min-h-11",
        "hover:bg-accent hover:text-accent-foreground",
        active ? "bg-accent text-accent-foreground" : "text-muted-foreground",
        collapsed && "justify-center px-0")}>
      <Icon className={cn("size-5 shrink-0", active && "text-primary")} aria-hidden="true" />
      <span className={cn(collapsed && "sr-only")}>{label}</span>
    </a>
  )
  if (!collapsed) return link
  return (
    <Tooltip>
      <TooltipTrigger asChild>{link}</TooltipTrigger>
      <TooltipContent side="right">{label}</TooltipContent>
    </Tooltip>
  )
}

// dense: the desktop sidebar. Smaller rows with a mouse so that a 768 px high screen shows more (U-05); 44 px again for touch.
function NavList({ current, roles, collapsed, dense, onNavigate }: {
  current: string; roles?: string[]; collapsed?: boolean; dense?: boolean; onNavigate?: () => void
}) {
  const { lang, t } = useI18n()
  const label = useLabel()
  return (
    <nav aria-label={t("shell.main")} lang={lang} className={cn("flex flex-col", dense ? "gap-0.5" : "gap-1")}>
      {groupsFor(roles).map((g) => (
        <div key={g.key} className={cn("flex flex-col", dense ? "gap-0.5" : "gap-1")} role="group" aria-label={g.label ? label(`group.${g.key}`, g.label) : undefined}>
          {g.label && <div className={cn(dense ? "mt-2 mb-0.5 px-3" : "mt-4 mb-1 px-3",
            "text-xs font-semibold tracking-wide text-muted-foreground uppercase",
            collapsed && "sr-only")}>{label(`group.${g.key}`, g.label)}</div>}
          {g.items.map((i) => <NavLink key={i.key} item={i} active={i.key === current} collapsed={collapsed} dense={dense}
            onNavigate={onNavigate} />)}
        </div>
      ))}
    </nav>
  )
}

const THEME_ICON: Record<Theme, React.ReactNode> = {
  light: <Sun aria-hidden="true" />, dark: <Moon aria-hidden="true" />, system: <Monitor aria-hidden="true" />,
}

export function ThemeMenu() {
  const { theme, setTheme } = useTheme()
  const { t } = useI18n()
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="size-11" aria-label={t("theme.button", { theme })}>
          {THEME_ICON[theme]}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuLabel>{t("theme.title")}</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={theme} onValueChange={(v) => setTheme(v as Theme)}>
          <DropdownMenuRadioItem value="light">{t("theme.light")}</DropdownMenuRadioItem>
          <DropdownMenuRadioItem value="dark">{t("theme.dark")}</DropdownMenuRadioItem>
          <DropdownMenuRadioItem value="system">{t("theme.system")}</DropdownMenuRadioItem>
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

/** Interface language. Shown only when the server allows draft translations; the label says what is and is not translated. */
export function LanguageMenu() {
  const { lang, setLang, t } = useI18n()
  const allowed = allowedLanguages()
  if (allowed.length < 2) return null
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="size-11" aria-label={t("lang.button", { language: LANGUAGES[lang].english })}>
          <Languages aria-hidden="true" /></Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
        <DropdownMenuLabel>{t("lang.title")}</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={lang} onValueChange={(v) => setLang(v as Lang)}>
          {allowed.map((l) => <DropdownMenuRadioItem key={l} value={l} className="min-h-11"><span lang={l}>{LANGUAGES[l].name}</span>
            {l !== "en" && <span className="text-xs text-muted-foreground">{LANGUAGES[l].english}, {t("lang.draft")}</span>}</DropdownMenuRadioItem>)}
        </DropdownMenuRadioGroup>
        <DropdownMenuSeparator />
        <p className="px-2 py-1.5 text-sm text-muted-foreground" lang={lang}>{t("lang.notice")}</p>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export function DisplayMenu() {
  const { largeText, setLargeText, view, setView } = usePrefs()
  const { t } = useI18n()
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="size-11" aria-label={t("display.button",
          { view, large: largeText ? t("display.largeState") : "" })}><Type aria-hidden="true" /></Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuLabel>{t("display.view")}</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={view} onValueChange={(v) => setView(v as "simple" | "detailed")}>
          <DropdownMenuRadioItem value="simple">{t("display.simple")}</DropdownMenuRadioItem>
          <DropdownMenuRadioItem value="detailed">{t("display.detailed")}</DropdownMenuRadioItem>
        </DropdownMenuRadioGroup>
        <DropdownMenuSeparator />
        <DropdownMenuCheckboxItem checked={largeText} onCheckedChange={(v) => setLargeText(!!v)}>
          {t("display.large")}</DropdownMenuCheckboxItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function AccountMenu({ user }: { user: User }) {
  const qc = useQueryClient()
  const { t } = useI18n()
  const signOut = async () => {
    try { await api("POST", "/auth/logout") } finally {
      resetCsrf()
      qc.clear()
      forgetTests()
      window.location.assign("/vita")
    }
  }
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="size-11 rounded-full" aria-label={t("shell.account")}>
          <span className="flex size-8 items-center justify-center rounded-full bg-secondary text-secondary-foreground">
            <UserRound className="size-4" aria-hidden="true" />
          </span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-64">
        <DropdownMenuLabel className="font-normal">
          <div className="truncate text-sm font-medium">{user.email}</div>
          <div className="text-xs text-muted-foreground">{user.roles.join(", ") || t("shell.patientRole")}</div>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild><a href="/settings">{t("shell.settings")}</a></DropdownMenuItem>
        <DropdownMenuItem asChild><a href="/my-data">{t("shell.myData")}</a></DropdownMenuItem>
        <DropdownMenuItem asChild><a href="/health-profile">{t("shell.profile")}</a></DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={signOut}><LogOut aria-hidden="true" /> {t("shell.signout")}</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export function AppShell({ current, title, user, children, actions, fullHeight }: {
  current: string; title: string; user: User | null; children: React.ReactNode; actions?: React.ReactNode
  fullHeight?: boolean
}) {
  const [collapsed, setCollapsed] = React.useState(() => {
    try { return localStorage.getItem(COLLAPSE_KEY) === "1" } catch { return false }
  })
  const [drawer, setDrawer] = React.useState(false)
  const { lang, t } = useI18n()
  const label = useLabel()
  const toggle = () => setCollapsed((c) => {
    try { localStorage.setItem(COLLAPSE_KEY, c ? "0" : "1") } catch { /* ignore */ }
    return !c
  })
  const mobileItems = mobileFor(user?.roles)
  // A page low in a long menu is scrolled into view, so the reader sees where they are.
  const scroller = React.useRef<HTMLDivElement>(null)
  React.useEffect(() => {
    scroller.current?.querySelector('[aria-current="page"]')?.scrollIntoView?.({ block: "nearest" })
  }, [current])
  return (
    // overflow-x-clip: no horizontal overflow can make mobile browsers pan the viewport sideways. clip (not hidden)
    // creates no scroll container, so the sticky header still sticks; popovers are portalled outside this element.
    <div className="flex min-h-dvh overflow-x-clip bg-background">
      <a href="#main" lang={lang} className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md
        focus:bg-card focus:px-3 focus:py-2 focus:shadow">{t("shell.skip")}</a>
      {/* desktop sidebar */}
      {/* The outer column carries the background and border to the bottom of long pages; the inner panel sticks. */}
      <div className="hidden shrink-0 border-r bg-sidebar lg:block">
      <aside aria-label={t("shell.sidebar")} className={cn("sticky top-0 flex h-dvh flex-col",
        "transition-[width] duration-200", collapsed ? "w-[76px]" : "w-64")}>
        <div className={cn("flex h-16 items-center gap-2 border-b px-4", collapsed && "justify-center px-0")}>
          <a href="/overview" aria-label={t("shell.home")} className="rounded-md">
            <Logo variant={collapsed ? "symbol" : "inline"} size={collapsed ? 36 : 30} />
          </a>
        </div>
        <div ref={scroller} className="pv-nav-scroll min-h-0 flex-1 overflow-y-auto p-3">
          <NavList current={current} roles={user?.roles} collapsed={collapsed} dense />
        </div>
        <div className="border-t px-3 py-1.5">
          <Button variant="ghost" className={cn("min-h-11 w-full justify-start gap-3 text-muted-foreground",
            collapsed && "justify-center")} onClick={toggle} aria-expanded={!collapsed}
            aria-label={t(collapsed ? "shell.expand" : "shell.collapseSidebar")}>
            {collapsed ? <PanelLeftOpen aria-hidden="true" /> : <PanelLeftClose aria-hidden="true" />}
            {!collapsed && <span lang={lang}>{t("shell.collapse")}</span>}
          </Button>
        </div>
      </aside>
      </div>

      {/* mobile drawer */}
      <Sheet open={drawer} onOpenChange={setDrawer}>
        <SheetContent side="left" className="w-[85vw] max-w-xs p-0">
          <SheetHeader className="border-b">
            <SheetTitle><Logo size={28} /></SheetTitle>
            <SheetDescription className="sr-only">{t("shell.navigation")}</SheetDescription>
          </SheetHeader>
          <div className="overflow-y-auto p-3">
            <NavList current={current} roles={user?.roles} onNavigate={() => setDrawer(false)} />
            <div className="mt-4 flex items-center gap-1 border-t pt-3 sm:hidden">
              <span className="flex-1 px-3 text-sm text-muted-foreground">{t("shell.displayTheme")}</span>
              <LanguageMenu /><DisplayMenu /><ThemeMenu />
            </div>
          </div>
        </SheetContent>
      </Sheet>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-2 border-b bg-background/95 px-3 backdrop-blur
          supports-[backdrop-filter]:bg-background/80 max-sm:gap-1 max-sm:px-2 max-sm:[&_button]:size-[44px] sm:px-6">
          {/* fixed 44 px buttons on phones: with large text on a small screen the 112 button was cut off (AI-04) */}
          <Button variant="ghost" size="icon" className="size-11 lg:hidden" aria-label={t("shell.open")}
            onClick={() => setDrawer(true)}><Menu aria-hidden="true" /></Button>
          <a href="/overview" className="max-[359px]:hidden lg:hidden" aria-label={t("shell.home")}><Logo variant="symbol" size={30} /></a>
          <nav aria-label={t("shell.breadcrumb")} className="min-w-0 flex-1">
            <ol className="flex min-w-0 items-center gap-1 text-sm">
              <li className="hidden sm:block"><a href="/overview" className="inline-flex min-h-6 items-center text-muted-foreground hover:text-foreground">
                PreventVital</a></li>
              <li className="hidden sm:block" aria-hidden="true"><ChevronRight className="size-4 text-muted-foreground" /></li>
              {itemFor(current)?.parent && <>
                <li className="hidden text-muted-foreground md:block">{itemFor(current)!.parent}</li>
                <li className="hidden md:block" aria-hidden="true"><ChevronRight className="size-4 text-muted-foreground" /></li>
              </>}
              <li className="truncate font-semibold" aria-current="page">{title}</li>
            </ol>
          </nav>
          {actions}
          <a href="tel:112" className="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-emergency/30
            bg-emergency-soft px-3 text-sm font-semibold text-emergency-strong hover:bg-emergency hover:text-emergency-foreground"
            aria-label={t("shell.callEmergency")}>
            <Phone className="size-4" aria-hidden="true" /><span className="hidden sm:inline" lang={lang}>{t("shell.emergency")}</span> 112</a>
          <div className="hidden items-center sm:flex"><LanguageMenu /><DisplayMenu /><ThemeMenu /></div>
          {user ? <AccountMenu user={user} /> : null}
        </header>
        {/* VITA shows it beside the message box instead, where it stays in view */}
        {current !== "vita" && <HelpNow className="border-b" />}
        <main id="main" tabIndex={-1} className={cn("flex-1 pb-20 lg:pb-0", fullHeight && "flex min-h-0 flex-col")}>
          {children}
        </main>
      </div>

      {/* mobile bottom navigation */}
      <nav aria-label={t("shell.primary")} lang={lang} className="safe-bottom fixed inset-x-0 bottom-0 z-30 border-t bg-card lg:hidden">
        <ul className="grid grid-cols-5">
          {mobileItems.map((i) => {
            const Icon = i.icon
            const active = i.key === current
            return (
              <li key={i.key}>
                <a href={i.href} aria-current={active ? "page" : undefined}
                  className={cn("flex min-h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium",
                    active ? "text-primary" : "text-muted-foreground")}>
                  <Icon className="size-5" aria-hidden="true" />{label(i.short ? `short.${i.key}` : `nav.${i.key}`, i.short ?? i.label)}
                </a>
              </li>
            )
          })}
          <li>
            <button type="button" onClick={() => setDrawer(true)} className="flex min-h-14 w-full flex-col items-center
              justify-center gap-0.5 text-[11px] font-medium text-muted-foreground">
              <MoreHorizontal className="size-5" aria-hidden="true" />{t("shell.more")}
            </button>
          </li>
        </ul>
      </nav>
    </div>
  )
}
