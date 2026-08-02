# Software Access & Troubleshooting Guide

**Department:** IT Support
**Audience:** All Employees
**Last Updated:** July 2026

---

## 1. Purpose

This guide explains how to request access to company software and how to resolve the most common software issues without needing to open a support ticket. If your issue isn't resolved after following these steps, submit a ticket to IT Support and reference the section number you followed.

---

## 2. Requesting Access to a Software Tool

Use this process for tools such as Asana, JIRA, Adobe Creative Cloud, Salesforce, Slack, and other licensed company applications.

**Steps:**

1. Go to the **IT Service Portal** (`itsupport.siliconvalleytech.co`) and select **New Request > Software Access**.
2. Select the application from the dropdown list. If it isn't listed, choose **Other** and enter the exact name and vendor.
3. Specify the **access level** needed (e.g., Viewer, Editor, Admin, Board Member).
4. Enter your **manager's email address** for approval. Requests without manager approval will not be processed.
5. Add a one-sentence business justification (e.g., "Joining the Product Development team for Q3 sprint work").
6. Submit the request. You will receive an automated confirmation email with a ticket number.

**Typical turnaround:** 1–2 business days after manager approval.

**Status check:** Log into the IT Service Portal and view **My Requests** to see real-time status.

**Escalation:** If a request is pending more than 3 business days, reply to the confirmation email with "URGENT" in the subject line, or contact your IT Business Partner directly.

---

## 3. Setting Up a Shared Google Calendar

1. In Google Calendar, click the **+** next to "Other calendars" and select **Create new calendar**.
2. Name the calendar clearly (e.g., "Marketing Team – Events") and click **Create calendar**.
3. Click the new calendar under "My calendars," then select **Settings and sharing**.
4. Under **Share with specific people or groups**, click **Add people and groups**.
5. Enter team member email addresses and assign a permission level:
   - **See only free/busy** – for broad visibility without details
   - **See all event details** – standard for team members
   - **Make changes to events** – for co-organizers
   - **Manage sharing** – for calendar owners/admins only
6. Click **Send**. Team members will receive an email invite to add the calendar.

---

## 4. Resolving App Crashes or Software Conflicts

Follow these steps in order before submitting a ticket:

1. **Restart the application.** Close it completely (check Task Manager/Activity Monitor to confirm it isn't still running) and reopen it.
2. **Check for updates.** Open the application's Help or Settings menu and select "Check for Updates." Install any pending updates and restart.
3. **Restart your machine.** Many conflicts are resolved by a full reboot, which clears memory conflicts between background processes.
4. **Check for conflicting software.** If the crash started after installing a new application, try temporarily disabling or uninstalling that application to confirm it's the cause.
5. **Clear the application cache** (if applicable):
   - Windows: `%appdata%\[AppName]\Cache`
   - Mac: `~/Library/Caches/[AppName]`
   Delete the contents of the Cache folder, then relaunch the app.
6. **Collect crash logs** if the issue persists:
   - Windows: Open Event Viewer > Windows Logs > Application, and export the most recent error log.
   - Mac: Open Console app, search the app name, and export the relevant log.
7. **Submit a ticket** with the crash logs attached, the approximate time of the crash, and steps to reproduce it if known.

---

## 5. Internal Web Application / Browser Compatibility Issues

1. Confirm you are using a **supported browser**: Chrome (latest), Edge (latest), or Firefox (latest). Internet Explorer and Safari are not officially supported for internal tools.
2. Clear your browser cache and cookies:
   - Chrome: Settings > Privacy and Security > Clear browsing data > select "Cached images and files" and "Cookies" > Clear data.
3. Disable browser extensions one at a time to check for conflicts, particularly ad blockers or script blockers.
4. Try accessing the application in an **incognito/private window** to rule out extension or cache issues.
5. Confirm you're on the **company VPN** if the application is hosted on an internal network.
6. If the issue persists, submit a ticket including: browser name and version, operating system, a screenshot of the error, and the exact URL.

---

## 6. Email Client Sync Issues

1. Confirm your internet connection is stable by loading a webpage in your browser.
2. Check the account status in your email client (File > Account Settings) to confirm the account shows as "Connected," not "Disconnected" or "Needs Attention."
3. Remove and re-add the email account:
   - Outlook: File > Account Settings > Account Settings > select account > Remove, then re-add using your company email and SSO login.
   - Apple Mail: Mail > Settings > Accounts > select account > minus (–) button to remove, then re-add.
4. If sync still fails, this may indicate a corrupted local profile. **Do not attempt manual profile file edits or data recovery yourself** — this requires IT assistance to avoid data loss.
5. Submit a ticket labeled "Email Sync – Possible Corrupted Profile" and include the error message shown, your email client and version, and whether the issue is on desktop, mobile, or both.

---

## 7. Updating Your Intranet Profile

1. Log into the intranet at `intranet.siliconvalleytech.co` using your company SSO credentials.
2. Click your name or avatar in the top-right corner and select **My Profile**.
3. Click **Edit Profile**.
4. Update the relevant fields (job title, department, phone extension, profile photo).
5. Click **Save Changes**. Updates typically appear across the intranet within 15 minutes.
6. If changes don't save or the page errors out, clear your browser cache (see Section 5, Step 2) and try again before submitting a ticket.

---

## 8. Software License Activation Failures

1. Confirm you are connected to the company network or VPN — most license servers only validate over the internal network.
2. Fully close and reopen the application to trigger a fresh license check.
3. Check the license expiration date in the application's **About** or **License** menu.
4. Restart your machine to clear any cached license tokens.
5. If activation still fails, submit a ticket labeled "License Activation Failure" and include: application name and version, the exact error message, and your device asset tag (found on the sticker on your laptop or via **Settings > About**).

---

## 9. When to Escalate Directly to IT (Skip Self-Service Steps)

Submit a ticket immediately, without attempting the steps above, if:

- The issue affects **multiple users** across a team or floor.
- You suspect a **security incident** (e.g., unexpected account activity, phishing, malware).
- The application handles **sensitive or regulated data** (finance, legal, HR) and is behaving unexpectedly.
- You've already attempted the relevant steps above and the issue persists.

---

## 10. How to Submit a Ticket

1. Go to `itsupport.siliconvalleytech.co` and select **New Request > Report an Issue**.
2. Choose the category that best matches your issue (e.g., Software, Account, Network).
3. Include:
   - A clear, specific subject line
   - Steps you've already tried (reference the section number from this guide)
   - Screenshots or error messages, if available
   - Your device name/asset tag
4. Set the priority honestly:
   - **Low** – Cosmetic issue, no impact on work
   - **Medium** – Inconvenient but workable
   - **High** – Blocking your work
   - **Urgent** – Blocking multiple people or a critical business process
5. Submit and note your ticket number for follow-up.

---

*For questions about this guide, contact IT Support at itsupport@siliconvalleytech.co.*
