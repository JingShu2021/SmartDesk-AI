# VPN Guide

**Department:** IT Support
**Audience:** All Remote and Hybrid Employees
**Last Updated:** July 2026

---

## 1. Purpose

This guide explains how to install, configure, and troubleshoot the company VPN client on Windows, Mac, and Linux. It also covers common connection errors and who to contact when self-service steps don't resolve an issue. VPN access is required to reach internal tools such as shared drives, internal web applications, and the intranet when working outside the office network.

---

## 2. Supported VPN Client

SiliconValleyTech uses **GlobalProtect (Palo Alto Networks)** as the standard corporate VPN client for all employees.

- **Portal address:** `vpn.siliconvalleytech.co`
- **Supported operating systems:** Windows 10/11, macOS 12 (Monterey) and later, and Ubuntu 20.04/22.04 LTS
- **Authentication:** Company SSO credentials + MFA (see the Account Management & Password Reset Guide for MFA setup)
- **Not supported:** Personal VPN apps, third-party VPN browser extensions, or unmanaged/personal devices. Only company-issued or company-enrolled devices may connect to the corporate VPN.

---

## 3. Before You Begin

1. Confirm your device is enrolled in company device management (MDM). Unenrolled devices will be blocked at the VPN portal login screen.
2. Confirm MFA is set up on your account — VPN login requires MFA on every connection.
3. Ensure you have local administrator rights on your machine, or request installation assistance from IT if you don't (standard for shared or kiosk devices).

---

## 4. Installation — Windows

1. Open a browser and go to `vpn.siliconvalleytech.co`.
2. Log in with your company email and password when prompted.
3. Complete the MFA challenge (authenticator app push or code).
4. On the portal welcome page, click **Download Windows 64-bit GlobalProtect Agent**.
5. Once downloaded, run `GlobalProtect64.msi` and follow the installer prompts, accepting the default installation path.
6. After installation completes, launch **GlobalProtect** from the Start menu.
7. In the GlobalProtect app, enter the portal address `vpn.siliconvalleytech.co` in the **Portal** field and click **Connect**.
8. Log in again with your company credentials and complete the MFA prompt.
9. Once connected, the GlobalProtect icon in the system tray will show a green checkmark, and the app will display "Connected."

---

## 5. Installation — macOS

1. Open a browser and go to `vpn.siliconvalleytech.co`.
2. Log in with your company email and password, then complete the MFA challenge.
3. On the portal welcome page, click **Download macOS 32/64-bit GlobalProtect Agent**.
4. Open the downloaded `.pkg` file and follow the installer prompts.
5. If macOS blocks the installer, go to **System Settings > Privacy & Security**, scroll to the security notice near the bottom, and click **Allow Anyway**, then re-run the installer.
6. Once installed, open **GlobalProtect** from Launchpad or Applications.
7. Enter the portal address `vpn.siliconvalleytech.co` and click **Connect**.
8. Log in again with your company credentials and complete the MFA prompt.
9. Approve the system permission prompts for VPN configuration and network extensions when asked (required for the client to establish a tunnel).
10. Once connected, the GlobalProtect icon in the menu bar will show a connected status.

---

## 6. Installation — Linux (Ubuntu 20.04/22.04)

1. Open a browser and go to `vpn.siliconvalleytech.co`, log in, and complete the MFA challenge.
2. On the portal welcome page, download the **GlobalProtect Linux .deb package**.
3. Open a terminal and navigate to the download location, then install with:
   ```
   sudo dpkg -i GlobalProtect_deb-*.deb
   sudo apt-get install -f
   ```
4. Launch the client from the terminal:
   ```
   globalprotect launch-ui
   ```
5. In the GlobalProtect app, enter the portal address `vpn.siliconvalleytech.co` and click **Connect**.
6. Log in with your company credentials and complete the MFA prompt.
7. Once connected, confirm the tunnel is active by running:
   ```
   globalprotect show --status
   ```
   This should return `Status: Connected`.

**Note:** Linux support is available for engineering and IT staff on approved distributions. If your role requires Linux VPN access and it isn't already provisioned, submit a ticket requesting Linux client approval.

---

## 7. Connecting and Disconnecting (All Platforms)

- **To connect:** Open GlobalProtect, ensure the portal field shows `vpn.siliconvalleytech.co`, and click **Connect**. Complete MFA when prompted.
- **To disconnect:** Click the GlobalProtect icon in your system tray/menu bar and select **Disconnect**.
- **Auto-connect on startup:** In GlobalProtect Settings, toggle **Connect on Login** if you want the VPN to attempt connection automatically when your device starts.

---

## 8. Common Errors and Fixes

### 8.1 "Unable to connect to the GlobalProtect service"

1. Confirm you have an active internet connection (try loading any website).
2. Restart the GlobalProtect service:
   - Windows: Open **Services** (`services.msc`), find **GlobalProtect**, right-click and select **Restart**.
   - Mac: Restart the GlobalProtect app via the menu bar icon > Quit, then relaunch.
3. Restart your machine if the issue persists.

### 8.2 "Certificate is invalid or expired"

1. Confirm your device's system date and time are set to automatic/network time — certificate validation fails if the clock has drifted.
2. Sign out of GlobalProtect completely and sign back in to force a fresh certificate handshake.
3. If the error persists, your device certificate may need to be reissued. Submit a ticket labeled "VPN Certificate Issue."

### 8.3 VPN Connects but Internal Sites/Drives Are Unreachable

1. Confirm the connection status shows "Connected," not "Connecting" or "Connected — Limited."
2. Disconnect and reconnect fully rather than assuming a stale connection will refresh.
3. Flush your DNS cache:
   - Windows (Command Prompt as Administrator): `ipconfig /flushdns`
   - Mac (Terminal): `sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder`
4. Confirm you're trying to reach an internal-only resource (e.g., `intranet.siliconvalleytech.co`) and not a public site, which VPN does not affect.

### 8.4 Intermittent Disconnections / Dropped Tunnel

1. Switch from Wi-Fi to a wired connection if possible, to rule out unstable Wi-Fi as the cause.
2. If on Wi-Fi, move closer to your router or switch to a 5GHz network if available.
3. Disable any personal VPN, proxy, or firewall software running alongside GlobalProtect — conflicting network tools are a common cause of drops.
4. If disconnections continue on a stable, wired connection, submit a ticket labeled "VPN Intermittent Disconnects" and include the approximate times of drops and your general location (home, coffee shop, hotel, etc.).

### 8.5 MFA Prompt Never Arrives During VPN Login

1. Confirm your phone has signal/internet connectivity for push notifications or SMS.
2. Check that you don't have multiple MFA methods causing confusion — try the authenticator app code manually instead of waiting for a push notification.
3. If no code arrives through any method, see the MFA troubleshooting steps in the Account Management & Password Reset Guide (Section 4).

### 8.6 "This device is not authorized to connect" / MDM Enrollment Error

1. This indicates your device is not enrolled in company device management. Personal or unenrolled devices cannot connect to the VPN.
2. Contact IT to confirm your device's enrollment status and complete enrollment if needed — this cannot be self-resolved.

---

## 9. Security Reminders

- Never share your VPN credentials or MFA codes with anyone, including IT staff — legitimate IT requests will never ask for your MFA code directly.
- Always disconnect from VPN when not actively working, especially on public or shared networks.
- Do not install VPN client versions from any source other than `vpn.siliconvalleytech.co`. Third-party download sites may distribute compromised installers.
- Report any unexpected VPN login prompts you did not initiate immediately (see Section 10).

---

## 10. Escalation Contacts

| Situation | Contact | Notes |
|---|---|---|
| Standard installation/connection issues | IT Service Portal (`itsupport.siliconvalleytech.co`) — category **RemoteWork** | 1–2 business day response |
| VPN blocking your work right now | IT Support Hotline: **1-800-555-0142** (24/7) | Use for High/Urgent priority only |
| Suspected compromised credentials or unexpected VPN login | Security Team: **security@siliconvalleytech.co** | Report immediately, do not wait for a ticket response |
| Device not enrolled in MDM | IT Asset Management: **itassets@siliconvalleytech.co** | Required before VPN access can be granted |
| Linux client access requests | IT Service Portal — category **Software Access** | Requires manager and role justification |

---

## 11. How to Submit a Ticket

1. Go to `itsupport.siliconvalleytech.co` and select **New Request > Report an Issue**.
2. Choose **RemoteWork** as the category.
3. Include:
   - Operating system and GlobalProtect version (found under GlobalProtect > About)
   - The exact error message or a screenshot
   - Your general network context (home Wi-Fi, hotel, public network, wired/wireless)
   - Steps you've already tried, referencing the relevant section of this guide
4. Set the priority honestly:
   - **Low** – Minor inconvenience, no work impact
   - **Medium** – Inconvenient but workable
   - **High** – Blocking your work
   - **Urgent** – Security concern, or blocking multiple people/critical business processes
5. Submit and note your ticket number for follow-up.

---

*For questions about this guide, contact IT Support at itsupport@siliconvalleytech.co.*
