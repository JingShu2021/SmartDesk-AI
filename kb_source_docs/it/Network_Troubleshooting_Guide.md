# Network Troubleshooting Guide

**Department:** IT Support
**Audience:** All Employees
**Last Updated:** July 2026

---

## 1. Purpose

This guide covers how to diagnose and resolve common network issues, including Wi-Fi connectivity, slow internet, network printer problems, and shared drive access. For VPN-specific issues, see the VPN Guide. For account/password issues, see the Account Management & Password Reset Guide.

---

## 2. Wi-Fi Connection Issues

**If your device won't connect to the office Wi-Fi:**

1. Confirm Wi-Fi is enabled on your device (check the airplane mode toggle is off).
2. Forget the network and reconnect:
   - Windows: Settings > Network & Internet > Wi-Fi > Manage known networks > select the network > Forget. Reconnect and re-enter the password.
   - Mac: System Settings > Wi-Fi > click the (i) next to the network > Forget This Network. Reconnect and re-enter the password.
3. Confirm you're connecting to the correct network name:
   - **SVT-Corp** – standard employee network (requires company SSO login)
   - **SVT-Guest** – visitor network only, no access to internal resources
4. Restart your device's Wi-Fi adapter:
   - Windows: Settings > Network & Internet > Wi-Fi > toggle off, wait 10 seconds, toggle on.
   - Mac: Click the Wi-Fi icon in the menu bar > Turn Wi-Fi Off, wait 10 seconds, Turn Wi-Fi On.
5. If you can see the network but authentication fails repeatedly, confirm your account password hasn't expired (see the Account Management & Password Reset Guide).
6. If the issue persists on multiple devices in the same location, this may indicate an access point outage — submit a ticket labeled "Wi-Fi Outage – [Floor/Location]" so facilities can be notified.

---

## 3. Slow Internet Connection

1. Run a speed test at `speedtest.siliconvalleytech.co` (internal tool) and note the download/upload results.
2. Confirm whether the slowdown is affecting **all sites** or just specific internal tools — if only internal tools are slow, this may be a VPN or application issue rather than general internet.
3. Check how many devices are connected to your network segment. On shared office Wi-Fi, heavy bandwidth users (e.g., large file uploads/downloads, video calls) can affect others nearby.
4. Restart your router/access point if you're working from a location with your own equipment (home office): unplug for 30 seconds, then plug back in and wait 2 minutes for it to fully reconnect.
5. If on office Wi-Fi, move closer to the nearest access point or try a wired connection at your desk if available.
6. Close bandwidth-heavy background applications (cloud sync tools, streaming, large downloads) and re-test.
7. If speeds remain consistently below **50% of expected** for your connection type after these steps, submit a ticket labeled "Slow Internet" and include your speed test results, location, and time of day the issue occurs.

---

## 4. Network Printer Issues

### 4.1 Printer Disconnects Intermittently / Requires Manual IP Reconfiguration

1. Confirm the printer is powered on and connected to the network (check for a network/Wi-Fi indicator light on the printer itself).
2. On the printer's control panel, check the current IP address under **Network Settings > TCP/IP**.
3. Compare this to the IP address configured in your computer's printer settings:
   - Windows: Settings > Bluetooth & Devices > Printers & Scanners > select the printer > Printer Properties > Ports tab.
   - Mac: System Settings > Printers & Scanners > select the printer > right-click/Options & Supplies.
4. If the IP addresses don't match, this indicates the printer's IP has changed — likely because it's using a dynamic (DHCP) address instead of a static one.
5. **Do not repeatedly reconfigure the IP manually as a permanent fix.** This is a symptom of a configuration issue that should be corrected centrally. Submit a ticket labeled "Printer – Requires Static IP Assignment" including the printer's name/location and current IP, so IT can assign a permanent static or reserved address.

### 4.2 General Printer Connectivity Issues

1. Confirm the printer displays "Ready" or "Online" on its control panel, not an error or paper-related message.
2. Restart the print spooler:
   - Windows: Open Services (`services.msc`), find **Print Spooler**, right-click and select **Restart**.
   - Mac: System Settings > Printers & Scanners > remove the printer (minus button), then re-add it.
3. Remove and re-add the printer on your device using the correct network printer name (check with a teammate or the label on the printer if unsure).
4. If multiple people report the same printer being unreachable, this is a network-side or printer-side issue — submit a ticket rather than continuing individual troubleshooting.

### 4.3 Paper Jams and Physical Issues

1. Open all access panels indicated by the printer's on-screen instructions and gently remove jammed paper in the direction of normal paper travel — do not pull against the mechanism.
2. Check that paper is loaded correctly in the tray (not overfilled, aligned with guides).
3. If jams are frequent (multiple times per week), this may indicate a hardware fault. Submit a ticket labeled "Printer Hardware – Frequent Jams" for a facilities/vendor service request.

---

## 5. Shared Network Drive Access Issues

1. Confirm you're connected to the correct network — shared drives require either office Wi-Fi/wired connection or an active VPN connection when working remotely.
2. Confirm you're logged in with your correct company account, not a cached or personal account.
3. Try accessing the drive using its full network path (e.g., `\\fileserver\department\foldername` on Windows, or `smb://fileserver/department/foldername` on Mac) rather than a saved shortcut, which may be pointing to an outdated location.
4. Restart your device to clear any stale cached credentials tied to the shared drive.
5. If you're seeing a **permission denied** error on a drive you previously had access to:
   - This typically indicates a permissions change, not a connectivity issue.
   - Do not attempt to modify sharing permissions yourself.
   - Submit a ticket labeled "Access Issue – Shared Network Drive" including the exact folder path and a screenshot of the error message.
6. If this is your **first time** requesting access to a shared drive, follow the access request process in the Account Management & Password Reset Guide (Section 5) rather than troubleshooting connectivity.

---

## 6. VPN-Related Network Analysis Requests

If your issue involves irregular VPN connectivity requiring detailed network analysis (e.g., intermittent tunnel drops, client/server-side configuration mismatches):

1. First complete the standard VPN troubleshooting steps in the VPN Guide (Section 8) before requesting a network analysis.
2. If VPN connects successfully but network behavior is inconsistent (e.g., some internal resources reachable, others not), document exactly which resources fail and which succeed.
3. Submit a ticket labeled "VPN Network Analysis Required" with this documentation — this type of issue typically requires IT to inspect both client-side and server-side logs and cannot be resolved through self-service steps alone.

---

## 7. Diagnostic Information to Gather Before Contacting IT

Having the following ready significantly speeds up resolution:

- **Device name/asset tag** (Settings > About, or the sticker on your laptop)
- **Network name** you're connected to (Wi-Fi SSID or "Wired")
- **Location** (office floor, home, or other remote location)
- **Speed test results**, if applicable (`speedtest.siliconvalleytech.co`)
- **Exact error messages or screenshots**
- **Time the issue started**, and whether it's constant or intermittent
- **Whether other people nearby are experiencing the same issue**

---

## 8. When to Escalate Directly to IT (Skip Self-Service Steps)

Submit a ticket immediately, without attempting the self-service steps above, if:

- The issue is affecting **an entire floor or multiple teams** at once (possible outage).
- You suspect **unauthorized access** to a shared drive or network resource.
- The issue involves a **production system or customer-facing service**.
- You've already completed the relevant self-service steps and the issue persists.

---

## 9. How to Submit a Ticket

1. Go to `itsupport.siliconvalleytech.co` and select **New Request > Report an Issue**.
2. Choose **Network** as the category.
3. Include the diagnostic information listed in Section 7.
4. Set the priority honestly:
   - **Low** – Minor inconvenience, no work impact
   - **Medium** – Inconvenient but workable
   - **High** – Blocking your work
   - **Urgent** – Suspected outage affecting multiple people, or a critical business process
5. Submit and note your ticket number for follow-up.

---

*For questions about this guide, contact IT Support at itsupport@siliconvalleytech.co.*
