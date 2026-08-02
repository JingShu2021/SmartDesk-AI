# Hardware & Peripherals Guide

**Department:** IT Support
**Audience:** All Employees
**Last Updated:** July 2026

---

## 1. Purpose

This guide covers setup and troubleshooting for workstation hardware and peripherals, including multi-monitor configuration, default printer setup, digital signage, and requesting new or replacement equipment. For network-related printer connectivity issues, see the Network Troubleshooting Guide (Section 4). For biometric login hardware, see the Security & MFA Handbook (Section 7).

---

## 2. Multi-Monitor Setup

### 2.1 Configuring Dual/Multiple Monitors — Windows

1. Connect each monitor to your laptop or docking station using the appropriate cable (HDMI, DisplayPort, or USB-C).
2. Right-click on the desktop and select **Display Settings**.
3. Under **Multiple Displays**, confirm both monitors are detected. If not, click **Detect**.
4. Drag the monitor icons in the layout view to match their physical left-to-right arrangement on your desk — this ensures your mouse moves between screens correctly.
5. Set your **Main Display** by selecting the monitor and checking "Make this my main display."
6. Choose your display mode:
   - **Extend these displays** – separate workspace across both monitors (most common)
   - **Duplicate these displays** – mirror the same content on both
7. Adjust resolution and scaling per monitor under the same Display Settings page if text appears too small or large.
8. Click **Apply**, then **Keep changes** when prompted.

### 2.2 Configuring Dual/Multiple Monitors — macOS

1. Connect each monitor using the appropriate cable or adapter.
2. Go to **System Settings > Displays**.
3. Confirm all monitors appear in the display list. If not, hold **Option** and click **Detect Displays**.
4. Click **Arrange** and drag the monitor icons to match their physical desk arrangement.
5. Drag the white menu bar strip to the display you want as your primary screen.
6. Under each display's settings, choose **Extend Display** or **Mirror Displays** depending on your preference.
7. Adjust resolution per display using the **Resolution** options (Default or Scaled) if needed.

### 2.3 Monitor Not Detected

1. Confirm the cable is fully seated at both ends and try a different cable if available, to rule out a faulty cable.
2. If using a docking station, disconnect and reconnect the dock's connection to your laptop.
3. Try a different port on your laptop or dock (some ports are video-only or data-only).
4. Restart your machine with the monitor connected — some display configurations are only detected at boot.
5. If the monitor still isn't detected after these steps, submit a ticket labeled "Monitor Not Detected" including the monitor model, cable type, and whether you're using a docking station.

---

## 3. Default Printer Setup

1. Confirm you're connected to the office network (Wi-Fi or wired) or, if remote, connected to VPN.
2. **Windows:**
   - Go to Settings > Bluetooth & Devices > Printers & Scanners.
   - Click **Add device** and select your floor's printer from the list (named by floor/location, e.g., "SVT-Floor3-Printer").
   - Once added, click the printer, select **Set as default**.
3. **macOS:**
   - Go to System Settings > Printers & Scanners.
   - Click **Add Printer, Scanner, or Fax** and select your floor's printer from the list.
   - Right-click the printer in the list and select **Set Default Printer**.
4. Print a test page to confirm the setup: right-click the printer > **Printer Properties** > **Print Test Page** (Windows), or select the printer in a print dialog and click Print (Mac).
5. If your floor's printer doesn't appear in the device list, confirm you're on the correct network and refer to Section 4 for general connectivity troubleshooting, or submit a ticket labeled "Printer Not Listed" with your floor/location.

---

## 4. Printer Connectivity Issues

For printer connectivity issues (offline status, intermittent disconnects, IP configuration problems), see the Network Troubleshooting Guide, Section 4. If the printer is online and reachable but produces poor print quality, jams frequently, or has a hardware fault, follow the steps below.

### 4.1 Poor Print Quality

1. Check toner/ink levels via the printer's control panel or software.
2. Run the built-in cleaning cycle from the printer's control panel menu (usually under Maintenance or Settings).
3. If streaks or fading persist after cleaning, the toner/ink cartridge likely needs replacement — submit a ticket labeled "Printer Supplies – [Location]" for a replacement request.

### 4.2 Frequent Paper Jams

See the Network Troubleshooting Guide, Section 4.3, for jam-clearing steps. If jams recur multiple times per week after following those steps, submit a ticket labeled "Printer Hardware – Frequent Jams" for a facilities/vendor service request.

---

## 5. Digital Signage Systems

### 5.1 Signage Not Updating Content

1. Confirm the signage display is powered on and shows an active picture (not a blank or frozen screen).
2. Check the network status indicator on the signage player unit (usually a small box connected to the display) — a red or amber light typically indicates a lost connection.
3. Restart the signage player unit: unplug it for 30 seconds, then plug it back in and allow 2–3 minutes for it to reboot and reconnect.
4. If content still isn't updating after a restart, this typically indicates a content management system (CMS) sync issue rather than a display problem. Submit a ticket labeled "Digital Signage – Content Not Updating" including the display's location and player unit ID (found on a label on the player box).

### 5.2 Requesting New Signage Content

1. Content updates are managed centrally through the signage CMS by the Facilities/Communications team, not by individual employees.
2. Submit content requests via the IT Service Portal under **New Request > Digital Signage Content**, including the target display location(s), desired content, and display date range.

---

## 6. Requesting New or Replacement Hardware

### 6.1 Standard Equipment Requests (monitors, keyboards, mice, docking stations, headsets)

1. Go to the IT Service Portal and select **New Request > Hardware Request**.
2. Select the equipment type from the catalog list.
3. Provide a business justification (e.g., "Second monitor for data analysis role").
4. Enter your manager's email for approval.
5. Standard equipment ships or is available for pickup within 3–5 business days of approval.

### 6.2 Replacement Due to Damage or Malfunction

1. Submit a ticket labeled "Hardware Replacement – [Item]" describing the issue.
2. If the device is under warranty and the fault is not due to physical damage, replacement is typically provided at no cost.
3. If damage appears to be physical (drops, liquid spills, cracked screens), a cost review may apply per company equipment policy — IT will confirm this during ticket triage.
4. Return the faulty unit to the IT desk (Building A, 2nd Floor) when picking up the replacement, unless otherwise instructed.

### 6.3 Loaner Equipment

If you need equipment urgently while a replacement or repair is processed:

1. Note in your ticket that a loaner is needed and specify the urgency.
2. Loaner equipment is available on a first-come, first-served basis from the IT desk and must be returned within 10 business days or when your permanent replacement arrives, whichever is sooner.

---

## 7. General Hardware Troubleshooting Checklist

Before submitting a ticket for any peripheral issue, try the following:

1. Confirm the device is powered on and, for wired peripherals, that the cable is fully seated at both ends.
2. For wireless peripherals, confirm batteries aren't depleted and the device is within range.
3. Try a different port (USB-A vs. USB-C, or a different physical port) to rule out a faulty port.
4. Restart your machine — many peripheral driver issues resolve after a fresh boot.
5. Check Device Manager (Windows) or System Information (Mac) to confirm the device is recognized by the operating system, even if it isn't functioning correctly.

---

## 8. Diagnostic Information to Gather Before Contacting IT

- Device name/asset tag
- Peripheral make/model (printer, monitor, dock, etc.)
- Exact error message or symptom description
- Whether the issue is constant or intermittent
- Location (floor/building, or home if remote)

---

## 9. When to Escalate Directly to IT (Skip Self-Service Steps)

Submit a ticket immediately, without attempting the self-service steps above, if:

- Multiple pieces of hardware in the same area are affected at once (possible power or infrastructure issue).
- A device shows signs of physical damage that could pose a safety risk (exposed wiring, burning smell, smoke).
- Equipment is needed urgently for a time-sensitive business commitment (e.g., a client presentation the same day).

---

## 10. How to Submit a Ticket

1. Go to `itsupport.siliconvalleytech.co` and select **New Request > Report an Issue**.
2. Choose **Hardware** as the category.
3. Include the diagnostic information listed in Section 8.
4. Set the priority honestly:
   - **Low** – Minor inconvenience, no work impact
   - **Medium** – Inconvenient but workable
   - **High** – Blocking your work
   - **Urgent** – Safety concern, or blocking a time-sensitive business commitment
5. Submit and note your ticket number for follow-up.

---

*For questions about this guide, contact IT Support at itsupport@siliconvalleytech.co.*
