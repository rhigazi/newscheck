# Session-Log

Append-only-Historie der Arbeitssessions: Start, Ende, Unter-Agenten, Lösch-Markierungen und Sperren-Freigaben. Heartbeats werden nicht geloggt.

Format: `- <ISO-Zeitstempel> <Ereignis>`
- 2026-12-17T08:49:27.752900+00:00 Start: sses_d7ccf524effdkSX9jWzCwRfCza (PM)
- 2026-12-17T08:55:34.743404+00:00 Start: sses_d7cc94c2affeCsqLZb6l8N1Vka (coder)
- 2026-12-17T08:55:35.226387+00:00 Start: sses_d7cc94c33ffe4XSeFQBTKsjaM0 (coder)
- 2026-12-17T08:55:38.565900+00:00 Unter-Agent: sses_d7cc94c33ffe4XSeFQBTKsjaM0 (coder) unter ses_d7ccf524effdkSX9jWzCwRfCza
- 2026-12-17T08:55:39.474336+00:00 Unter-Agent: sses_d7cc94c2affeCsqLZb6l8N1Vka (coder) unter ses_d7ccf524effdkSX9jWzCwRfCza
- 2026-12-17T08:55:44.642375+00:00 Sperre erworben: a12-risikobewertung-tages-und-wochenvorschau (Halter sses_d7cc94c33ffe4XSeFQBTKsjaM0)
