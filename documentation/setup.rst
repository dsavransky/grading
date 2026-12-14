.. _Setup:

Setup
==============

cornellGrading setup involves two steps:

#. Installation
#. API Token setup

Both steps must be completed prior to using the code.

Installation
---------------------------

From PyPI (recommended)
^^^^^^^^^^^^^^^^^^^^^^^^^^

To install from PyPI: ::

    pip install --user cornellGrading

Or, with optional dependencies required to push LaTeX into Canvas HTML: ::

    pip install --user cornellGrading[latex2html]

To install system-wide, omit the ``--user`` option. This requires administrative privileges on most systems.

.. note::

    The ``latex2html`` option requires the pandoc executable to be installed and in the system PATH.  For detailed pandoc installation instructions see here: https://pandoc.org/installing.html.  Additional functionality is available when pandoc-crossref is installed (see: https://github.com/lierdakil/pandoc-crossref).

From GitHub
^^^^^^^^^^^^^^^^^

If cloning from github, in the cloned grading directory: ::


    pip install --user .

or, to install in developer mode: ::


    pip install --user -e .

In order to also install requirements needed push LaTeX into Canvas HTML, do: ::


    pip install --user -e .[latex2html]

.. note::

    To upgrade to the latest version, just append ``--upgrade`` to whichever install command you originally used.  For example: ``pip install --upgrade --user cornellGrading``.

.. note::

   If your shell is zsh, you may need to add escape characters to all instances of square brackets (e.g. ``\[latex2html\]``).

Canvas API Token
-----------------------------
You must generate a Canvas API token in order to use the :py:class:`cornellGrading.cornellGrading` class.

To generate a token, in Canvas: 

#. Navigate to Account>Settings and scroll down to Approved Integrations
#. Click '+New Access Token'.  Copy the token.  **NB: It won't be displayed again.**

You will need to enter this token the first time you instantiate a :py:class:`cornellGrading.cornellGrading` object. If using Windows, you should save this token to a text file. Be sure that there is nothing other than the token in the file (white space afterwards is ok).

.. warning::

    Windows users working with a standard shell will be unable to copy/paste this token into the command prompt.  Windows users should use the ``canvas_token_file`` input when instantiating :py:class:`~cornellGrading.cornellGrading` for the first time, or retype it into the prompt.  Using a text file is recommended. 

.. note::

   The token is stored in your system's keychain as ``canvas_test_token1`` and will be automatically loaded on all subsequent :py:class:`cornellGrading.cornellGrading` instantiations.  If you need to change the local token, you must manually delete it from the keychain. The token is entered as a secure password, and so you will not see the cursor move as you enter it. The token will only be saved if the connection to Canvas is successful.

In order to load the token into your system's keychain, in python:

.. code-block:: python
    
    from cornellGrading import cornellGrading
    c = cornellGrading(canvas_token_file=r'path_to_token_file') #replace with fullpath to the text file with your token
 
You can also omit the ``canvas_token_file`` input, in which case you will be prompted to enter your token at the command line.

.. note::

    If entering your token at the prompt, you will not see the cursor move.  Just hit Enter when done.  Windows users must type the token out.  Others can copy/paste.

Qualtrics API Token
--------------------------------
You must generate a Qualtircs API token in order to use the :py:class:`cornellGrading.cornellQualtrics` class.

On the qualtrics site:

#. Navigate to: Account Settings>Qualtrics IDs
#. Click the 'Generate Token' button under API
#. This page also lists all other IDs you need to know

You will need to enter this token the first time you run :py:meth:`~.cornellGrading.setupQualtrics`.   If using Windows, you should save this token to a text file. Be sure that there is nothing other than the token in the file (white space afterwards is ok).

.. warning::

    Windows users working with a standard shell will be unable to copy/paste this token into the command prompt.  Windows users should use the ``qualtrics_token_file`` input when running :py:meth:`~.cornellGrading.setupQualtrics` for the first time, or just retype it into the prompt. Using a text file is recommended. 


.. note::

   The token is stored in your system's keychain as ``qualtrics_token`` and will be automatically loaded on all subsequent :py:meth:`~.cornellGrading.setupQualtrics` calls.  If you need to change the local token, you must manually delete it from the keychain. The token is entered as a secure password, and so you will not see the cursor move as you enter it. The token will only be saved if the connection to Canvas is successful.


In order to load the token into your system's keychain, in python:

.. code-block:: python
    
    from cornellGrading import cornellQualtrics
    c = cornellQualtrics(qualtrics_token_file=r'path_to_token_file') #replace with fullpath to the text file with your token
 
You can also omit the ``qualtrics_token_file`` input, in which case you will be prompted to enter your token at the command line.

.. note::

    If entering your token at the prompt, you will not see the cursor move.  Just hit Enter when done.  Windows users must type the token out.  Others can copy/paste.


Qualtrics De-Anonymization
-----------------------------
By default, Cornell anonymizes all survey responses, regardless of how you have set up your survey.  To fix this, go to https://it.cornell.edu/qualtrics. Find the link labeled 'Allow your account to view name, email, IP address, and location fields in survey reporting' - click the link and submit a ticket requesting to allow your account to view names and emails in survey responses.


simplelists API Token
---------------------------

You must have a simplelists API token for each list you wish to manage using the tools in :py:class:`cornellGrading.simplelists` class.

To generate your API token(s), create a CIT ticket requesting tokens for each account associated with each list you wish to manage. Note that you must already be a manager of these lists. You will generally receive your tokens via secure file transfer within a few business days. 

Using a plain text editor, create a file called ``credential.json``.  The contents of the file should be key:value pairs where the key is the account name and the value is the API token for that account. For example:

.. code-block:: json 

    {
        "EMAIL_LIST1-L-account":"CAJgeo1bepNW2bpQWPDlrnhT8hwOAZCE",
        "EMAIL_LIST2-L-account":"CAJgeo1bepNW2bpQWPDlrnhT8hwOAZCE"
    }

.. note::

    Unlike in the example, each token will be unique.  Also, note that there should **not** be a comma at the end of the final entry. 

On Windows systems, this file needs to be copied into ``%APPDATA%`` directory.  Hit Win+R, type ``%appdata%``, and hit Enter.  In the explorer window that pops up, create a new directory called ``simplelists``.  Copy or move your ``credential.json`` file to this directory.

On all other systems (macOS, Linux), this file needs to be in the ``.config`` directory under your home directory. In a terminal, from the directory containing your ``credential.json`` file, run:

.. code-block:: bash

    mkdir -p ~/.config/simplelists
    cp credentials.json ~/.config/simplelists/

.. note::

    Your credentials file can be updated at any time, either to change the API tokens or to add new ones.  Just make sure that you are editing the file in the correct location for your system. Your credentials given full access to the mailing lists you administer.  Keep them private, and do not commit them to any repository or share them with anyone.


Box OAuth 2.0 Configuration
-----------------------------

The :py:class:`cornellGrading.box.Box` class accesses Box as you, using a Box Platform application with User Authentication (OAuth 2.0). It can access your own files and folders and anything shared with your Box account. Unlike server (JWT) apps, OAuth 2.0 apps do not require authorization by a Box enterprise administrator. The required Box SDK is installed automatically along with cornellGrading.

Creating the OAuth 2.0 App
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

#. Go to the Cornell Box Developer Console at https://cornell.app.box.com/developers/console and log in with your Cornell credentials if prompted.
#. Click the **New App +** button (top right).
#. Fill in an app name (for example, ``cornellGrading``)
#. Under App Type, select **User**
#. Click **Create**
#. The new app's Configuration page should appear (if it doesn't, click the three dot icon on the app in the Platform Apps listing and select **Configure App**)
#. In the Redirect URI box, you should see ``https://app.box.com``.  Click in the box and enter ``http://localhost:8080``. You should now have two entries in that box. 
#. Expand **Content Actions** and make sure that "Write all files and folders stored in Box" is checked.
#. Expand **Administrative Actions** and ensure that **none** of the checkboxes are checked. 
#. Expand **Developer Actions** and ensure that **none** of the checkboxes are checked. 
#. Click **Save** (at the top of the page)
#. In the **App Details** dialog on the right-hand side of the screen (if it is not open, click the icon to the left of the **Save** button) you will find the Client ID and Client Secret needed in the next step.

.. note::

    The **Developer Token** button on the same Configuration tab generates a temporary token valid for 60 minutes.  This is useful for quick testing, but is not used by cornellGrading.

Creating the Configuration File
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Using a plain text editor, create a file called ``config.json`` with the following contents, substituting your app's Client ID and Client Secret:

.. code-block:: json

    {
        "client_id": "YOUR_CLIENT_ID",
        "client_secret": "YOUR_CLIENT_SECRET",
        "redirect_uri": "http://localhost:8080"
    }

The ``redirect_uri`` value must exactly match the redirect URI entered in the app configuration.

On Windows systems, this file needs to be copied into ``%APPDATA%`` directory.  Hit Win+R, type ``%appdata%``, and hit Enter.  In the explorer window that pops up, create a new directory called ``box``.  Copy or move your ``config.json`` file to this directory.

On all other systems (macOS, Linux), this file needs to be in the ``.config`` directory under your home directory. In a terminal, from the directory containing your ``config.json`` file, run:

.. code-block:: bash

    mkdir -p ~/.config/box
    cp config.json ~/.config/box/

First Use
^^^^^^^^^^^

The first time you create a :py:class:`cornellGrading.box.Box` object, it will print a Box authorization URL and attempt to open it in your default web browser (pass ``open_browser=False`` to only print it). In the browser, log in with your Cornell credentials and click **Grant access to Box**. Box then redirects your browser to ``http://localhost:8080``, where cornellGrading temporarily listens to capture the authorization automatically; the browser will display "Box authorization received" and you may close the window.  By default, cornellGrading waits up to 5 minutes for you to complete this step (this can be changed with the ``timeout`` argument).

.. note::

    If port 8080 is already in use on your machine, choose a different port (e.g., ``http://localhost:8081``), and update the redirect URI both in your app's configuration in the Box Developer Console and in your ``config.json``.

If your redirect URI is not on ``localhost``, cornellGrading will instead prompt you to paste in the full address of the page your browser was redirected to.  Box authorization codes expire 30 seconds after they are issued, so this must be done promptly.

You can re-run the authorization at any time by calling :py:meth:`cornellGrading.box.Box.authorize`.

cornellGrading saves the resulting access and refresh tokens to a ``tokens.json`` file in the same directory as ``config.json``, and refreshes them automatically on subsequent uses.  You will only need to repeat the browser authorization step if cornellGrading has not been used with Box for more than 60 days (the lifetime of a Box refresh token), or if the tokens file is deleted.

.. note::

    Both ``config.json`` and ``tokens.json`` grant access to your Box account.  Keep them private, and do not commit them to any repository or share them with anyone.
