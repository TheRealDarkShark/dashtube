DashTube (self-hosted version)
==============================

A YouTube-style site for Geometry Dash videos uploaded before January 16,
2017, the day Geometry Dash update 2.1 came out. Nothing uploaded on or
after that day is listed. Dates are US Pacific time, the way YouTube shows
them.

It shows YouTube's real thumbnails and channel pictures, plays each video
inside the page with YouTube's own player, and can show the video's YouTube
comments under it. Only comments need an API key.

The time machine
----------------
The pill at the top right ("Frozen at Jan 15, 2017") opens the time
machine:
  - Pick an update (1.0 ... 2.0) to see only the videos uploaded while it
    was the newest version. The pill then reads "Frozen at 1.9"; hover it
    for the exact dates. Tick "Also show videos from before it" to include
    everything older too.
  - Or pick a range of updates (for example 1.1 through 1.5), or freeze the
    site on any day.
The choice is kept in the address (?at=1.9, ?at=1.1-1.5, ?at=2015-03-03),
so a link opens the same frozen view.

Each update starts on the first day it was out on any platform (US dates):
  1.0 Aug 13 2013   1.1 Sep 10 2013   1.2 Oct 14 2013   1.3 Nov 20 2013
  1.4 Dec 26 2013   1.5 Jan 30 2014   1.6 Mar 25 2014   1.7 May 21 2014
  1.8 Aug 7 2014    1.9 Nov 9 2014    2.0 Aug 26 2015   2.1 Jan 16 2017
Sources: the official Geometry Dash wiki (geometrydash.wiki.gg, Update
pages), App Store version history, gd.miraheze.org/wiki/Updates. Some
sources are a day later, because they date releases in European time.
Each date was checked against the archive itself: the first gameplay of
each update's new levels was uploaded on or after its date (for 1.7, a
video recorded inside the game on the evening of May 21, US time).

It has to be opened through a web server, not by double-clicking
index.html: browsers block the page from reading data.json, and YouTube
blocks its player, on pages opened as files.

Settings and the 2015 look
--------------------------
Open Settings from the Settings link in the side menu (in the 2015 look,
the blue Settings button at the top right), or add #settings to the
address. The settings are:

  - Look: "Modern" (the default) or "2015". The 2015 look recreates how
    YouTube looked in 2015: a white page, red and blue, and the older home
    and watch pages.
  - Theme: system, light or dark. The 2015 look is always light.
  - Comments: the default order (Most relevant, Newest or Oldest) and
    whether later comments show too (see 3. below).
  - Autoplay: when a video ends, play the first Up Next video. Off by
    default.
  - Your data: empty Watch later, History or Subscriptions, remove the
    API key, or reset all settings. Each one asks first.

Settings are remembered per browser: another browser, or a private
window, starts with the defaults. Subscriptions are local too. They are
kept in this browser only, and nothing is sent to YouTube.

In the 2015 look:
  - Dates count back from the frozen day, not from today: "3 days ago"
    means three days before the day the site is frozen on. Videos after
    that day show their exact date.
  - Subscriber counts, like counts and full descriptions were fetched
    from YouTube in December 2026, so they do not update. A count that
    YouTube hides shows no number.
  - Dislike counts are estimates from Return YouTube Dislike
    (https://returnyoutubedislike.com/). When you open a video in the
    2015 look, the page asks that site for the count, sending only the
    video id. If the request fails, the dislike count and bar are hidden.


1. Run it on your own computer
------------------------------
Open a terminal in this folder and run:

    python3 -m http.server 8000

Then open  http://localhost:8000  in your browser.
(On Windows, use "python" instead of "python3".)


2. Or put it online for free (to share it)
------------------------------------------
Upload index.html, data.json, and the ui and extra folders (with
everything in them) to any static host, for example GitHub Pages: make
a new public repository, add them all, then turn on Settings > Pages >
"Deploy from a branch" (main, root folder).
Your site appears at  https://YOUR-NAME.github.io/REPO-NAME/


3. Turn on comments (needs a free YouTube API key)
---------------------------------------------------
YouTube has no embeddable comment section. It only shares comments
through the YouTube Data API, which needs a key:

  a. Go to https://console.cloud.google.com/ and create a project.
  b. APIs & Services > Library > "YouTube Data API v3" > Enable.
  c. APIs & Services > Credentials > Create credentials > API key.
  d. Recommended: edit the key and restrict it.
       - Application restrictions: "Websites", and add the address you
         use, e.g.  http://localhost:8000/*  or
         https://YOUR-NAME.github.io/*
       - API restrictions: "YouTube Data API v3" only.
  e. Open any video in DashTube and paste the key into the Comments box.

The key is saved only in your browser (localStorage) and is sent only to
Google. Use "Remove API key" under Comments to forget it.

Quota: the free quota is 10,000 units a day; each 100 comments read
costs 1 unit, so normal use won't come close.

Comments are shown only up to the day selected in the time machine (the
frozen day; with no selection, before January 16, 2017). Above the list,
choose Most relevant, Newest or Oldest. "Show later comments too" turns
the day limit off. The same default can be set under Settings.

YouTube cannot sort oldest first or filter by date, so the page reads the
comments itself, 100 at a time (1 unit per 100 comments, about half a
second per 100), and picks out the right ones. Oldest reads every comment
on the video, however many there are. Most videos take a few seconds. The
largest video here has about 95,000 comments: that takes several minutes
and up to about 950 units of the day's quota. Most relevant is the list
YouTube itself gives, and it ends by itself.

While Newest or Oldest is reading, the list says "Reading comments... 12,300
so far" and shows a Stop button. Stop keeps what has been read and offers
"Keep looking" to go on. Until Oldest has finished, its list is headed
"Oldest found so far". It also includes the period's comments that Most
relevant already showed, so the two lists never disagree. Newest stops as
soon as it has 20 comments from the period, because those are the newest
ones. Changing the sort or the video stops the reading.

If a read fails, or the quota runs out part way, the comments read so far
stay on the page, the list says it is incomplete, and "Try again" carries
on from there.

In the 2015 look, the sort is a grey menu button (Top comments, Newest
first, Oldest first), and the heading shows the number of comments in the
period once Newest or Oldest has read them all.

"Share your thoughts" and "Reply" open YouTube in a new tab. This site
cannot post comments, because that needs a Google sign-in. "View replies"
opens a comment's replies on this page. They are read when you open them,
100 at a time (1 unit per 100 replies), and the same day limit applies:
replies after the day are hidden unless "Show later comments too" is on.
Long comments have "Read more".

Some videos can't be played inside other sites because their owner turned
off embedding; YouTube's player then shows a "Watch on YouTube" link.


4. Rebuilding the video list (data.json)
----------------------------------------
tools/build_data.py collects the list from YouTube (Python 3 with the
"requests" package). Every step is resumable; raw results go to
tools/cache/ (not committed).

    python tools/build_data.py search    # day-by-day YouTube search, slow
    python tools/build_data.py grow      # list Geometry Dash channels'
                                         # uploads, look up each video, find
                                         # more channels
    python tools/build_data.py avatars   # channel pictures
    python tools/build_data.py build     # write data.json
    python tools/build_data.py audit     # check it; prints samples to eyeball

Or let it run unattended until done:

    python tools/build_data.py finish --search-rate 0.5

That runs the remaining searches (waiting out YouTube's blocks), then the last
channel round and pictures, and saves data.json every 20 minutes along the
way. Each save writes a new file, audits it, and only then swaps it in, so
stopping it or a power cut never leaves a broken data.json. If it stops,
run the same command again; it continues where it left off.
("python tools/build_data.py save" does one such save by itself.)

A video is listed when it was uploaded before Jan 16, 2017, has at least
1,000 views, and its title, tags or description name Geometry Dash (also
its Russian, Korean, Japanese and Chinese names), or it comes from a
channel that is mostly Geometry Dash and its title names a Geometry Dash
level, creator or difficulty. Uploads from channels named after the game
are listed too, unless they are about something else, such as another game
or music. Videos about other games are
left out even when their tags mention Geometry Dash, and so are songs
uploaded before the game used them (a musician's own upload counts only
once its main level was out).

YouTube blocks an address that sends requests too fast, for ten minutes to
an hour or more; the builder slows down and waits these out. While a block
lasts, YouTube search may also ask you to prove you're not a robot in your
own browser.

Video lookups are the step YouTube blocks first. With a YouTube Data API
key (the same free key as for comments, see 3. above; leave its "Websites"
restriction off, or make a second key without it, since the builder is not
a website) they go through Google's official API instead, 50 videos per
quota unit, and channel pictures too:

    python tools/build_data.py details --key YOUR_KEY   # key is saved
    python tools/build_data.py grow                     # later runs reuse
                                                        # the saved key
    python tools/build_data.py avatars

If the day's quota runs out, the builder stops and says so; it resets at
midnight US Pacific time. Add --no-api to ignore a saved key.

The 2015 look needs extra data: subscriber counts, like counts, comment
counts and full descriptions. The extras step fetches them:

    python tools/build_data.py extras                  # about 730 units
    python tools/build_data.py extras --key YOUR_KEY   # if no key is saved
    python tools/build_data.py extras --refresh        # fetch again

It uses the same YouTube API key as details, and writes the results to
extra/, next to index.html. That is about 730 units in all, well within a
day's quota. It is resumable: if it stops, run the same command again.
Upload extra/ with the site (see 2. above).

