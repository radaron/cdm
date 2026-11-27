# How to Use the Web Page

## Login

Enter the email address and password provided by your administrator, then click **Log In**. After login, the TMDB page opens unless you were following a link to another page.

Use the sidebar to navigate. On smaller screens, open it with the menu button. **Language** switches between English and Hungarian, and **Log Out** ends your current login session.

![Login Screenshot](images/screenshots/login.png)

## Status Page

Select a device tab to see its downloads and progress. The selected tab also shows the number of torrents reported by that device. Status updates automatically.

- Use **Search active downloads** to filter the selected device's list by name.
- Use the play and pause buttons to resume or stop a torrent.
- Use the trash button to delete a torrent and its downloaded data, then confirm the prompt.
- Click a torrent's name to open its details in a new tab.

Commands are sent to the client; their effects appear in subsequent status updates.

![Status Screenshot](images/screenshots/status.png)

## Settings Page

### Ncore Credentials

You can optionally save your own Ncore username and password. Enter both and click **Save**. A saved password is displayed as a placeholder. To replace the credentials, enter the password again before saving. To remove the credentials, click the trash button and confirm.

### Change Your Login Password

Under **Change login password**, check the displayed account email, enter the new password in **New Password** and **Confirm Password**, then click **Save**. Both passwords must match. This changes your web login password, separately from your Ncore credentials.

![Settings Screenshot](images/screenshots/settings.png)

## Devices Page

Each device corresponds to one client (1 device ↔ 1 client). Enter a unique name under **Add New Device** and click **Add Device**.

![Devices Screenshot](images/screenshots/devices.png)

The **Active** badge means the client is connected to the server and can report download statuses and retrieve torrents. **Inactive** means it is not currently connected.

### Copy a Device Token

Click the copy icon next to **Token** on the device card. A confirmation message appears when the token is copied. Use this token when configuring the client.

![Device Token Screenshot](images/screenshots/devices_token.png)

### Download Paths and Sharing

Click the gear button at the bottom left of a device card to open its settings.

- Set download paths for movies, series, music, books, programs, games, and the default category. Scroll inside the dialog to reach all paths.
- Under **Device Owners**, add or remove existing users by their email addresses to share the device. Keep at least one valid owner.
- Click **Save** to apply changes, or **Close** to discard them.

![Device Settings Screenshot](images/screenshots/device_setting.png)

### Delete or Clean a Device

The trash button deletes a device after confirmation. The broom button queues a cleanup instruction for the device's configured download paths. Cleanup deletes files and folders that no longer belong to torrents reported by the torrent client. The success message confirms that the instruction was queued; the client performs the cleanup.

## Download Page

Search Ncore by entering a search pattern, selecting a category and search field (**name** or **imdb**), then clicking **Search**. Use the page controls to browse results.

Each result shows its category, size, seeders, and leechers. Click its title to open the torrent details in a new tab.

![Download Screenshot](images/screenshots/download.png)

- With one device, **Download** adds the item directly to that device's download queue.
- With multiple devices, **Download** opens a menu to choose the target device. Unavailable devices are disabled for that result.
- With no devices, the download button is disabled. Add a device first.

A success message confirms that the torrent was added to the queue. Follow its progress on **Status**.

![Download Button Screenshot](images/screenshots/download_button.png)

## TMDB Integration

The TMDB page initially displays popular movies and series. Enter a title and click **Search** to find other titles, then use the page controls to browse results. Cards show the media type, rating, poster, and overview. Click a title to open its IMDb page.

Click the download icon to open the Ncore download search with the title's **IMDb ID** already selected as the search pattern and field.

![TMDB Screenshot](images/screenshots/tmdb.png)

### Add a Movie to Your Wishlist

Movie cards with an IMDb ID also have an **Add to wishlist** bookmark button. Click it, choose a device and quality, then click **Save**. Series do not have this button.

![Add to Wishlist Screenshot](images/screenshots/wishlist_add.png)

## Wishlist Page

The wishlist lists saved movies with their target device, category, and date added. Adding a movie starts a background availability check. If a matching torrent is found, it is sent to the device and removed from the wishlist. Unavailable items remain on the list and are retried automatically once a week. An email summary reports the results.

- **Start download task** requests an immediate retry for your wishlist.
- **Last availability check** shows when the task last ran and whether it was scheduled or started manually.
- The trash button removes an item after confirmation.
- The close button on the explanation hides that description for this browser.

![Wishlist Screenshot](images/screenshots/wishlist.png)

## Admin Page

The **Admin** page is available only to administrators. It contains user creation, password changes, user deletion, and session management.

### Create or Delete Users

Under **Add New User**, enter the email, password, and name. Enable **Is Admin** if the new user should have administrator access, then click **Create User**.

Under **Delete User**, select the account email, click **Delete**, and confirm. You cannot delete your own account. Deleting a user also removes devices owned only by that user; devices shared with other users remain.

![Admin Screenshot](images/screenshots/admin.png)

### Change a User's Password

Under **Change User Password**:

1. Select the user's email address.
2. Enter the new password in **New Password** and **Confirm Password**.
3. Click **Set User Password**. The button is enabled when a user is selected and both password fields contain the same nonempty value.

A success message confirms the change and clears the password fields. Users can change their own passwords on **Settings**.

Changing a password does not revoke existing sessions. Use **Active Sessions** to revoke them when needed.

![Change User Password Screenshot](images/screenshots/admin_password.png)

### Manage Sessions

Scroll to **Active Sessions**. Sessions are grouped by user, showing the user's name, email, session count, and each session's client type, creation time, and last-used time. Sessions within each group are ordered by their most recent use.

Click the trash button (**Revoke**) on the session you want to end. Revocation happens immediately without a confirmation dialog, and the list refreshes after success. Repeat for each session you want to revoke.

Revoking a session prevents it from refreshing its login. An already-issued access token can continue working until it expires (up to 10 minutes), after which the user must log in again. You can also revoke your own session.

![Active Sessions Screenshot](images/screenshots/sessions.png)
