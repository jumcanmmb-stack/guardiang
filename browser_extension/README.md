# Guardian Local Browser Companion

This Manifest V3 extension connects Chrome or Microsoft Edge to the Guardian desktop app on the same computer. It is not installed automatically.

## Pairing

1. Start Guardian and open **Settings**.
2. In Chrome, open `chrome://extensions`; in Edge, open `edge://extensions`.
3. Turn on developer mode, choose **Load unpacked**, and select this `browser_extension` folder.
4. Open the Guardian extension popup. Enter the port shown in Guardian Settings and copy the pairing token into the popup.
5. Choose **Connect**. The browser will ask for optional access to the active tab and Guardian's local loopback service. Grant these only if you want website activity.
6. Start monitoring in Guardian. The extension will wait while monitoring is off or paused.

The default local port is 57318. Guardian may choose one of the next nine ports if the default is already in use; always use the current port shown in Settings.

## Data handled

The extension checks the Guardian session state before querying the active tab. While the session is active, it sends only the lowercase hostname, such as `docs.example.com`, to `127.0.0.1` on this computer. It sends no URL paths, query strings, fragments, page titles, page text, forms, passwords, screenshots, or tab identifiers. Guardian stores the hostname, a conservative **Needs checking** category, timestamps, and duration locally.

There are no content scripts and no external service connections. The extension uses Chrome's local extension storage only for the pairing token and local connection settings. Disconnect with the popup button. You can also revoke optional extension permissions in the browser's extension settings or regenerate the token in Guardian Settings.

The browser requests the tab permission only after you choose **Connect**. That permission lets the companion query the active tab's address while its code gates the query on Guardian reporting an active session. Browser wording may describe this permission broadly as access to browsing activity.
