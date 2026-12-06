# Functional & Structural Requirements — http://127.0.0.1:50617/

## Pages to Preserve or Migrate
- `/` (`landing_page`) — 5 section(s)
- `/about` (`about_page`) — 5 section(s)
- `/orphan` (`other`) — 3 section(s)
- `/services` (`service_listing`) — 3 section(s)
- `/services/design` (`service_detail`) — 4 section(s)
- `/interactive` (`other`) — 4 section(s)
- `/spa` (`other`) — 3 section(s)
- `/contact` (`contact_page`) — 3 section(s)
- `/old-about` (`about_page`) — 5 section(s)
- `/spa-child` (`other`) — 3 section(s)

## Interactive Behaviors to Preserve
- [/] **Menu** (button): Detected button element (static inspection only)
- [/about] **Menu** (button): Detected button element (static inspection only)
- [/orphan] **Menu** (button): Detected button element (static inspection only)
- [/services] **Menu** (button): Detected button element (static inspection only)
- [/services/design] **Menu** (button): Detected button element (static inspection only)
- [/interactive] **Tab One** (tab): Tab clicked (aria-selected: true -> true)
- [/interactive] **Tab Two** (tab): Tab clicked (aria-selected: false -> true)
- [/interactive] **How long does a redesign take?** (accordion_or_toggle): Toggled disclosure/menu (aria-expanded: None -> None)
- [/interactive] **More Info** (accordion_or_toggle): Toggled disclosure/menu (aria-expanded: false -> true)
- [/spa] **Menu** (button): Detected button element (static inspection only)
- [/contact] **inquiry-form** (form): Inspected form with 2 fields: name(text,required), email(email,required)
- [/old-about] **Menu** (button): Detected button element (static inspection only)
- [/spa-child] **Menu** (button): Detected button element (static inspection only)
