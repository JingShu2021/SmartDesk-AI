# Remote Work Setup Guide

**Department:** IT Support
**Audience:** All Remote and Hybrid Employees
**Last Updated:** July 2026

---

## 1. Purpose

This guide covers how to set up and troubleshoot remote access to your work environment, including Remote Desktop, file sync tools, and general connectivity requirements for working outside the office. For VPN client installation, see the VPN Guide. For account/MFA setup, see the Account Management & Password Reset Guide.

---

## 2. Prerequisites for Remote Work

Before setting up remote access, confirm you have:

1. A company-issued or company-enrolled device (personal devices cannot access Remote Desktop or company file systems — see Section 3.4).
2. VPN client installed and working (see the VPN Guide, Sections 4–7).
3. MFA enrolled on your account (see the Account Management & Password Reset Guide, Section 3).
4. A stable internet connection with a minimum of 10 Mbps download / 5 Mbps upload for standard remote work, or 25 Mbps / 10 Mbps if regularly using Remote Desktop or video calls.

---

## 3. Remote Desktop Setup

Remote Desktop allows you to connect to your office workstation or a virtual desktop from another device.

### 3.1 Setup on Windows

1. Connect to the company VPN first (Remote Desktop will not connect without an active VPN session).
2. Open **Remote Desktop Connection** (search "Remote Desktop" in the Start menu).
3. In the **Computer** field, enter your assigned remote desktop address (format: `[yourusername]-desktop.siliconvalleytech.co`). This is provided in your onboarding email or available via the IT Service Portal under **My Assets**.
4. Click **Show Options** to expand additional settings, then under the **Display** tab, adjust resolution to match your local screen for the best experience.
5. Click **Connect**, then enter your company username and password when prompted, followed by MFA confirmation.
6. On first connection, you may see a certificate warning — this is expected for internal certificates. Click **Yes** to continue.

### 3.2 Setup on macOS

1. Connect to the company VPN first.
2. Install the **Microsoft Remote Desktop** app from the Mac App Store if not already installed.
3. Open the app and click **Add PC**.
4. Enter your assigned remote desktop address in the **PC Name** field (same format as Section 3.1, Step 3).
5. Under **User Account**, select **Add User Account** and enter your company username and password.
6. Save the configuration, then double-click the new entry to connect. Complete the MFA prompt when it appears.

### 3.3 Setup on Tablet/Mobile (iOS/Android)

1. Install the **Microsoft Remote Desktop** app from the App Store or Google Play.
2. Ensure your tablet/phone is connected to the company VPN via the GlobalProtect mobile app (see the VPN Guide for mobile installation, or submit a ticket labeled "Mobile VPN Setup" if you need the mobile-specific installer link).
3. Open Microsoft Remote Desktop, tap **+** and select **Add PC**.
4. Enter your assigned remote desktop address and your company credentials.
5. Tap the saved connection to connect and complete the MFA prompt.

### 3.4 Personal Device Restrictions

Remote Desktop and direct file system access are restricted to company-managed devices only. If you need to work from a personal device temporarily, use the **web-based Virtual Desktop portal** at `vdi.siliconvalleytech.co`, which runs in a secure browser session and does not require device enrollment. Note that file downloads to personal devices are disabled in this mode for data security.

---

## 4. Common Remote Desktop Connectivity Issues

### 4.1 Remote Desktop Won't Connect

1. Confirm your VPN connection is active (see the VPN Guide, Section 7) — Remote Desktop requires VPN to be connected first in nearly all cases.
2. Confirm your remote desktop address is entered correctly, with no typos or extra spaces.
3. Confirm your office workstation (if connecting to a physical desktop rather than a virtual one) is powered on — Remote Desktop cannot wake a fully powered-off machine remotely.
4. Restart the Remote Desktop app and try again.
5. If the connection times out consistently, submit a ticket labeled "Remote Desktop Connection Failure" including your remote desktop address, VPN connection status, and the exact error message.

### 4.2 Remote Desktop Freezes or Sessions Keep Freezing Intermittently

1. Check your local internet connection stability by running a speed test at `speedtest.siliconvalleytech.co`.
2. Close unnecessary applications and browser tabs on your local device to free up resources.
3. Lower the display resolution/quality setting in your Remote Desktop client (Section 3.1, Step 4) — high resolution over a limited connection can cause freezing.
4. If freezing continues on a stable, tested connection, submit a ticket labeled "Remote Desktop Freezing" and include the approximate times sessions freeze and your connection speed test results.

### 4.3 Persistent Authentication Failures on Remote Desktop

1. Confirm your account password hasn't expired (see the Account Management & Password Reset Guide, Section 2).
2. Confirm your MFA device's clock is set to automatic/network time — authentication failures are frequently caused by MFA code timing drift.
3. Fully disconnect and reconnect your VPN session before retrying Remote Desktop login, as a stale VPN session can cause authentication to fail silently.
4. If authentication continues to fail across multiple attempts and devices, submit a ticket labeled "Remote Desktop Authentication Failure," as this may require a credential sync check on the backend.

---

## 5. Remote File Sync

### 5.1 Setting Up File Sync

1. Company files sync through the approved cloud storage client (Box or Google Drive, depending on your department — check with your manager if unsure).
2. Install the sync client from the IT Service Portal under **Software Access** if not already installed on your machine (see the Software Access & Troubleshooting Guide).
3. Sign in with your company SSO credentials and complete MFA.
4. Select which folders to sync locally under the client's **Preferences/Settings > Sync** options — syncing your entire drive is not recommended on devices with limited storage.

### 5.2 Files Not Syncing / Sync Errors

1. Confirm you have an active internet connection.
2. Check the sync client's status icon (usually in the system tray/menu bar) — a red or yellow icon typically indicates a paused or errored sync.
3. Manually trigger a sync by right-clicking the affected file/folder and selecting **Sync Now** or the equivalent option in your client.
4. Check available local disk space — sync will pause if your device is low on storage.
5. If specific files consistently fail to sync while others succeed, check the file name for unsupported characters or excessive length, which can block cloud sync.
6. If sync issues persist after these steps, submit a ticket labeled "Remote File Sync Issue" including the sync client used, affected folder/file names, and the exact error shown.

---

## 6. Home Network Recommendations

While home network setup is the employee's responsibility, the following recommendations reduce connectivity issues:

1. Use a wired connection for Remote Desktop or video-call-heavy work whenever possible.
2. If using Wi-Fi, ensure your router firmware is up to date and position your workstation within strong signal range.
3. Avoid running bandwidth-heavy applications (large downloads, streaming, cloud backups) during work hours if experiencing connectivity issues.
4. IT does not manage or troubleshoot personal home routers directly but can help determine whether an issue is network-side or company-system-side.

---

## 7. Diagnostic Information to Gather Before Contacting IT

- Device name/asset tag
- VPN connection status at the time of the issue
- Remote Desktop address or sync client used
- Exact error messages or screenshots
- Speed test results (`speedtest.siliconvalleytech.co`)
- Time the issue occurred and whether it's constant or intermittent

---

## 8. When to Escalate Directly to IT (Skip Self-Service Steps)

Submit a ticket immediately, without attempting the self-service steps above, if:

- You are completely locked out of Remote Desktop with a critical deadline at risk.
- You suspect unauthorized access to your remote session or synced files.
- The issue affects multiple remote employees at once (possible backend outage).

---

## 9. How to Submit a Ticket

1. Go to `itsupport.siliconvalleytech.co` and select **New Request > Report an Issue**.
2. Choose **RemoteWork** as the category.
3. Include the diagnostic information listed in Section 7.
4. Set the priority honestly:
   - **Low** – Minor inconvenience, no work impact
   - **Medium** – Inconvenient but workable
   - **High** – Blocking your work
   - **Urgent** – Security concern, or blocking multiple people/critical business processes
5. Submit and note your ticket number for follow-up.

---

*For questions about this guide, contact IT Support at itsupport@siliconvalleytech.co.*
