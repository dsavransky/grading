import getpass
import keyring
import requests
import zipfile
import tempfile
import io
import os
import warnings
from datetime import datetime
import numpy as np
import pandas
import pytz


class cornellQualtrics:
    """Class for io methods for Qualtrics

    Args:
        dataCenter (str):
            Root of datacenter url.  Defaults to Cornell value.
        qualtricsapi (str):
            API url.  Defaults to v3 (current).

    """

    def __init__(
        self,
        dataCenter="cornell.ca1",
        qualtricsapi=".qualtrics.com/API/v3/",
        qualtrics_token_file=None,
    ):
        """Save/Load qualtrics api token and verify connection

        Args:
            dataCenter (str):
                Root of datacenter url.  Defaults to Cornell value.
            qualtricsapi (str):
                API url.  Defaults to v3 (current).
            qualtrics_token_file (str):
                Full path to text file with qualtrics token on disk.

        Returns:
            None

        Notes:
            The dataCenter is the leading part of the qualtrics URL before
            "qualtrics.com"

            For an API token, on the qualtrics site, go to:
            Account Settings>Qualtrics IDs
            and click the 'Generate Token' button under API.

        .. warning::
            Windows users will have likely not be able to copy/paste this token into the
            command prompt.  The best course is to use the qualtrics_token_file input,
            or just retype it into the prompt.
        """

        self.dataCenter = dataCenter
        self.qualtricsapi = qualtricsapi

        apiToken = keyring.get_password("qualtrics_token", "cornell.ca1")
        if apiToken is None:
            if qualtrics_token_file is None:
                apiToken = getpass.getpass("Enter qualtrics token:\n")
            else:
                with open(qualtrics_token_file, "r") as f:
                    tmp = f.read()
                apiToken = tmp.strip()

            self.apiToken = apiToken
            self.setupHeaders()

            self.listSurveys()
            keyring.set_password("qualtrics_token", "cornell.ca1", apiToken)
            print("Connected to Qualtrics. Token Saved")
        else:
            self.apiToken = apiToken
            self.setupHeaders()

            self.listSurveys()
            print("Connected to Qualtrics.")

        # set directoryId, userId, and libraryId (default personal library)
        self.directoryId = self.getDirectoryId()
        self.whoami()

    def setupHeaders(self):
        """Generate standard headers

        Args:
            None

        Returns:
            None

        """

        # set up standard headers
        self.headers_tokenOnly = {
            "x-api-token": self.apiToken,
        }
        self.headers_post = {
            "x-api-token": self.apiToken,
            "content-type": "application/json",
            "Accept": "application/json",
        }
        self.headers_put = {
            "content-type": "application/json",
            "x-api-token": self.apiToken,
        }

    def whoami(self):
        """Populate userId and libraryId attributes

        Returns:
            None

        Notes:
            A user's personal (default) library ID is identical to their user ID,
            so ``self.libraryId`` is set equal to ``self.userId``.

        """

        baseUrl = f"https://{self.dataCenter}{self.qualtricsapi}whoami"
        response = requests.get(baseUrl, headers=self.headers_tokenOnly)

        self.userId = response.json()["result"]["userId"]
        self.libraryId = self.userId

    def expandResponse(self, response):
        """

        Args:
            response (requests.models.Response):
                Requests response from any relevant endpoint accessed with GET request

        Returns:
            list:
                list of all result elements

        """

        out = response.json()["result"]["elements"]

        while response.json()["result"]["nextPage"] is not None:
            response = requests.get(
                response.json()["result"]["nextPage"], headers=self.headers_tokenOnly
            )
            out += response.json()["result"]["elements"]

        return out

    def listSurveys(self, baseUrl=None):
        """Grab and store all available Qualtrics surveys

        Args:
            baseUrl (str):
                URL of the surveys endpoint page to query. Defaults to None (first
                page of ``/surveys``). Used internally to follow ``nextPage``
                pagination recursively.

        Returns:
            tuple:
                surveynames (list)
                surveyids (list)

        """

        if baseUrl is None:
            baseUrl = "https://{0}{1}surveys".format(self.dataCenter, self.qualtricsapi)

        # get surveys
        response = requests.get(baseUrl, headers=self.headers_tokenOnly)

        assert response.status_code == 200, "Connection error."

        # extract all survey names/ids
        surveynames = []
        surveyids = []
        for el in response.json()["result"]["elements"]:
            surveynames.append(el["name"])
            surveyids.append(el["id"])

        if response.json()["result"]["nextPage"]:
            tmpn, tmpi = self.listSurveys(baseUrl=response.json()["result"]["nextPage"])
            surveynames += tmpn
            surveyids += tmpi

        self.surveyNames = np.array(surveynames)
        self.surveyIds = np.array(surveyids)

        return surveynames, surveyids

    def getSurveyNames(self, renew=False):
        """Return a list of all current survey names.

        Args:
            renew (bool):
                Renew stored list of surveys (default False)

        Returns:
            list:
                All survey names

        """
        if renew:
            self.listSurveys()

        return self.surveyNames

    def getDirectoryId(self):
        """Return directory id

        Returns (str):
            The directory ID

        """
        baseUrl = "https://{0}{1}directories".format(self.dataCenter, self.qualtricsapi)
        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200, "Could not list directories."
        return response.json()["result"]["elements"][0]["directoryId"]

    def getSurveyId(self, surveyname, renew=False):
        """Find qualtrics survey id by name.  Matching is exact.

        Args:
            surveyname (str):
                Exact text of survey name
            renew (bool):
                Renew stored list of surveys (default False)

        Returns:
            str:
                Unique survey id

        """

        if renew:
            self.listSurveys()

        assert surveyname in self.surveyNames, "Couldn't find this survey."

        return self.surveyIds[self.surveyNames == surveyname][0]

    def getSurveyQuestions(self, surveyId):
        """Grab all available survey questions

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId

        Returns:
            requests.models.Response:
                The response object with the questions.

        """

        baseUrl = "https://{0}{1}survey-definitions/{2}/questions".format(
            self.dataCenter, self.qualtricsapi, surveyId
        )
        response = requests.get(baseUrl, headers=self.headers_tokenOnly)

        return response

    def getMailingLists(self, includeShared=False):
        """Grab all available Qualtrics mailing lists

        Args:
            includeShared (bool):
                If True, include all mailing lists accessible to user.  If False
                (defualt) include only those owned by user.

        Returns:
            list:
                all mailing list definitions

        """

        baseUrl = (
            f"https://{self.dataCenter}{self.qualtricsapi}directories/"
            f"{self.directoryId}/mailinglists"
        )
        if includeShared:
            response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        else:
            response = requests.get(
                baseUrl, headers=self.headers_tokenOnly, params={"ownerId": self.userId}
            )

        out = self.expandResponse(response)

        return out

    def getMailingListId(self, listName):
        """Find qualtrics mailinglist id by name.  Matching is exact.

        Args:
            listName (str):
                Exact text of list name

        Returns:
            str:
                Unique list id

        """

        res = self.getMailingLists()
        mailinglistid = None
        for el in res:
            if el["name"] == listName:
                mailinglistid = el["mailingListId"]
                break
        assert mailinglistid, "Couldn't find this mailing list."

        return mailinglistid

    def genMailingList(self, listName, libraryId=None):
        """Generate mailing list

        Args:
            listName (str):
                List name
            libraryId (str, deprecated):
                DEPRECATED and ignored.  Left only for backwards compatibility.

        Returns:
            str:
                Unique list id

        """

        data = {"name": listName}
        baseUrl = (
            f"https://{self.dataCenter}{self.qualtricsapi}directories/"
            f"{self.directoryId}/mailinglists"
        )
        response = requests.post(
            baseUrl,
            headers=self.headers_post,
            json=data,
        )
        assert response.status_code == 200, "Could not create mailing list."

        return response.json()["result"]["id"]

    def updateMailingList(self, listName, contacts, libraryId=None):
        """Synchronize mailing list with contents of spreadsheet/tabular data

        Args:
            listName (str):
                Mailing list name
            contacts (pandas.DataFrame):
                DataFrame containing the columns: 'First Name', 'Last Name', and 'Email'
            libraryId (str, dprecated):
                DEPRECATED and ignored.  Left only for backwards compatibility.


        Returns:
            None

        """

        try:
            mailingListId = self.getMailingListId(listName)
        except AssertionError:
            print(f"List {listName} does not exist.  Creating.")
            mailingListId = self.genMailingList(listName, libraryId=libraryId)
            for jj, row in contacts.iterrows():
                self.addListContact(
                    mailingListId, row["First Name"], row["Last Name"], row["Email"]
                )
            return

        # get contents of mailing list
        tmp = self.getListContacts(mailingListId)
        listids = []
        listemails = []
        for el in tmp:
            listids.append(el["contactId"])
            listemails.append(el["email"])
        listids = np.array(listids)
        listemails = np.array(listemails)

        # find missing
        missing = list(set(contacts["Email"]) - set(listemails))
        if len(missing) > 0:
            tmp = contacts.loc[contacts["Email"].isin(missing)]
            for jj, row in tmp.iterrows():
                print(f"Adding {row['Email']}")
                self.addListContact(
                    mailingListId, row["First Name"], row["Last Name"], row["Email"]
                )

        # find extraneous names
        extra = list(set(listemails) - set(contacts["Email"]))
        if extra:
            for e in extra:
                print(f"Removing {e}")
                self.deleteListContact(mailingListId, listids[listemails == e][0])

    def getListContacts(self, mailingListId):
        """Get all contacts in a mailing list

        Args:
            mailingListId (str):
                Unique id string of mailing lists.  Get either from we interface or via
                getMailingListId

        Returns:
            list:
                list of dicts encoding all mailing list contacts

        Notes:


        """
        baseUrl = (
            f"https://{self.dataCenter}{self.qualtricsapi}directories/"
            f"{self.directoryId}/mailinglists/{mailingListId}/contacts"
        )

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)

        assert response.status_code == 200, (
            "Could not get contacts for list {}.".format(mailingListId)
        )

        out = self.expandResponse(response)

        return out

    def dumpContacts(self, mailingListId):
        """Repackage all contacts in a mailing list into a pandas DataFrame

        Args:
            mailingListId (str):
                Unique id string of mailing lists.  Get either from we interface or via
                getMailingListId

        Returns:
            pandas.DataFrame:
                dataframe with all mailing list contacts.  Columns are 'First',
                'Last', 'Email', 'contactId', and 'directoryContactId'.

        Notes:
            Qualtrics uses two different contact identifiers.  The 'contactId'
            column holds the mailing list lookup id (CGC_...; the API's
            ``contactLookupId`` field), which is what
            ``createSingleContactDistribution`` requires.  The
            'directoryContactId' column holds the directory contact id (CID_...;
            the API's ``contactId`` field), which is what ``deleteListContact``
            requires.

        """

        contacts = self.getListContacts(mailingListId)

        fn = []
        ln = []
        email = []
        cid = []
        dcid = []

        for el in contacts:
            fn.append(el["firstName"])
            ln.append(el["lastName"])
            cid.append(el["contactLookupId"])
            dcid.append(el["contactId"])
            email.append(el["email"])

        contacts = pandas.DataFrame(
            {
                "First": fn,
                "Last": ln,
                "Email": email,
                "contactId": cid,
                "directoryContactId": dcid,
            }
        )

        return contacts

    def addListContact(self, mailingListId, firstName, lastName, email):
        """Add a contact to a mailing list

        Args:
            mailingListId (str):
                Unique id string of mailing lists.  Get either from we interface or via
                getMailingListId
            firstName (str):
                First name
            lastName (str):
                duh
            email (str):
                double duh

        Returns:
            None

        Notes:


        """

        baseUrl = (
            f"https://{self.dataCenter}{self.qualtricsapi}directories/"
            f"{self.directoryId}/mailinglists/{mailingListId}/contacts"
        )

        data = {
            "firstName": firstName,
            "lastName": lastName,
            "email": email,
        }

        response = requests.post(baseUrl, json=data, headers=self.headers_post)
        assert response.status_code == 200, "Could not add contact to list."

    def deleteListContact(self, mailingListId, contactId):
        """Remove a contact from a mailing list

        Args:
            mailingListId (str):
                Unique id string of mailing lists.  Get either from we interface or via
                getMailingListId
            contactId (str):
                Directory contact id (CID_...) of contact to remove.  This is the
                ``contactId`` field returned by getListContacts, or the
                'directoryContactId' column of dumpContacts.

        Returns:
            None

        Notes:
            Do not pass the ``contactLookupId`` (CGC_...) here.  Qualtrics returns
            200 for that id but does not remove the contact.


        """

        baseUrl = (
            f"https://{self.dataCenter}{self.qualtricsapi}directories/"
            f"{self.directoryId}/mailinglists/{mailingListId}/contacts/{contactId}"
        )

        response = requests.delete(baseUrl, headers=self.headers_post)
        assert response.status_code == 200, "Could not remove contact from list."

    def genDistribution(self, surveyId, mailingListId):
        """Create a survey distribution for the given mailing list

        Args:
            surveyId (str):
                Unique id string of survey.  Get either from web interface or via
                getSurveyId
            mailingListId (str):
                Unique id string of mailing lists.  Get either from we interface or via
                getMailingListId

        Returns:
            list:
                Dicts containing unique links ['link'] for each person in the mailing
                list ['email']

        Notes:


        """

        baseUrl = "https://{0}{1}distributions".format(
            self.dataCenter, self.qualtricsapi
        )

        data = {
            "surveyId": surveyId,
            "linkType": "Individual",
            "description": "distribution %s"
            % datetime.now().strftime("%Y-%m-%dT%H:%M:%S%Z"),
            "action": "CreateDistribution",
            "mailingListId": mailingListId,
        }

        response = requests.post(baseUrl, json=data, headers=self.headers_post)
        assert response.status_code == 200

        distributionId = response.json()["result"]["id"]

        baseUrl2 = "https://{0}{3}distributions/{1}/links?surveyId={2}".format(
            self.dataCenter, distributionId, surveyId, self.qualtricsapi
        )
        response2 = requests.get(baseUrl2, headers=self.headers_tokenOnly)

        out = response2.json()["result"]["elements"]

        while response2.json()["result"]["nextPage"] is not None:
            response2 = requests.get(
                response2.json()["result"]["nextPage"], headers=self.headers_tokenOnly
            )
            out += response2.json()["result"]["elements"]

        return out

    def getDistributionLinks(self, distributionId, surveyId):
        """Retrieve distribution info

        Args:
            distributionId (str):
                Unique id string of distribution.
            surveyId (str):
                Unique id string of survey.

        Returns:
            list:
                dicts of surveylinks for all members of original contact list used

        Notes:
            Only the links of those people actually included in the distribution will
            be real


        """

        baseUrl = "https://{0}{1}distributions/{2}/links?surveyId={3}".format(
            self.dataCenter, self.qualtricsapi, distributionId, surveyId
        )

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200

        return response.json()["result"]["elements"]

    def createSingleContactDistribution(
        self,
        surveyId,
        mailingListId,
        contactId,
        subject,
        cmsg="",
        replyTo="no-reply@cornell.edu",
        fromName="A Survey Robot",
    ):
        """Create a survey distribution for the given mailing list

        Args:
            surveyId (str):
                Unique id string of survey.  Get either from web interface or via
                getSurveyId
            mailingListId (str):
                Unique id string of mailing lists.  Get either from we interface or via
                getMailingListId
            contactId (str):
                Mailing list lookup id (CGC_...) of contact.  This is the
                ``contactLookupId`` field returned by getListContacts, or the
                'contactId' column of dumpContacts.  The directory contact id
                (CID_...) is rejected by the API.
            subject (str):
                Subject line
            cmsg (str):
                Custom message to add to standard email
            replyTo (str):
                Reply-to address
            fromName (str):
                From string

        Returns:
            str:
                distribution id
        Notes:


        """

        baseUrl = "https://{0}{1}distributions".format(
            self.dataCenter, self.qualtricsapi
        )

        msg = (
            """<p>{}</p>\n\n""".format(cmsg)
            + """<p><strong>Follow this link to the Survey: </strong><br />\n"""
            + """${l://SurveyLink?d=Take the Survey}</p>\n\n"""
            + """<p>Or copy and paste the URL below into your internet browser:"""
            + """<br />\n${l://SurveyURL}</p>"""
        )

        data = {
            "message": {"messageText": msg},
            "recipients": {
                "mailingListId": mailingListId,
                "contactId": contactId,
            },
            "header": {
                "fromEmail": "invitation@surveys.mail.cornell.edu",
                "replyToEmail": replyTo,
                "fromName": fromName,
                "subject": subject,
            },
            "surveyLink": {"surveyId": surveyId, "type": "Individual"},
            "sendDate": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        }

        response = requests.post(baseUrl, json=data, headers=self.headers_post)
        assert response.status_code == 200

        return response.json()["result"]["id"]

    def createReminderDistribution(
        self,
        distributionId,
        libraryId,
        messageId,
        subject,
        sendDate,
        replyTo="no-reply@cornell.edu",
        fromName="A Survey Robot",
    ):
        """Create a survey reminder distribution

        Args:
            distributionId (str):
                Unique id string of existing distribution
            libraryId (str):
                Unique id string of library
            messageId (str):
                Unique id string of reminder message
            subject (str):
                Subject line
            sendDate (datetime.datetime):
                Send date
            replyTo (str):
                Reply-to address
            fromName (str):
                From string

        Returns:
            str:
                distribution id
        Notes:


        """

        baseUrl = "https://{0}{1}distributions/{2}/reminders".format(
            self.dataCenter, self.qualtricsapi, distributionId
        )

        data = {
            "message": {"libraryId": libraryId, "messageId": messageId},
            "header": {
                "fromEmail": "invitation@surveys.mail.cornell.edu",
                "replyToEmail": replyTo,
                "fromName": fromName,
                "subject": subject,
            },
            "sendDate": sendDate.replace(tzinfo=None).isoformat() + "Z",
        }

        response = requests.post(baseUrl, json=data, headers=self.headers_post)
        assert response.status_code == 200

        return response.json()["result"]["distributionId"]

    def listDistributions(self, surveyId):
        """Get all survey distribution ids for the given survey ID

        Args:
            surveyId (str):
                Unique id string of survey.  Get either from web interface or via
                getSurveyId

        Returns:
            list:
                Dicts containing distributions

        .. warning::
            .. deprecated:: 2.28.0
                Use :py:meth:`cornellGrading.cornellQualtrics.getSurveyDistributions`
                instead.

        """
        warnings.warn(
            "`listDistributions` is deprecated and will be removed in a future "
            "release. Use `getSurveyDistributions` instead",
            DeprecationWarning,
        )

        baseUrl = "https://{0}{1}distributions?surveyId={2}".format(
            self.dataCenter, self.qualtricsapi, surveyId
        )

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200

        return response.json()["result"]["elements"]

    def getSurveyDistributions(self, surveyId):
        """Get the ids of all distributions associated with a survey

        Args:
            surveyId (str):
                Unique id string of survey.  Get either from web interface or via
                getSurveyId

        Returns:
            list:
                Distribution id strings (empty if the survey has no distributions)

        Notes:
            https://api.qualtrics.com/234bb6b16cf6d-list-distributions

        """

        baseUrl = "https://{0}{1}distributions?surveyId={2}".format(
            self.dataCenter, self.qualtricsapi, surveyId
        )

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200

        return [d["id"] for d in self.expandResponse(response)]

    def getDistribution(self, surveyId, distributionId):
        """Get a distribution

        Args:
            surveyId (str):
                Unique id string of survey.  Get either from web interface or via
                getSurveyId
            distributionId (str):
                Unique id string of distribution.

        Returns:
            dict:
                Dictionary encoding distribution definition and stats

        Notes:
            https://api.qualtrics.com/f5b1d8775d803-get-distribution

        """

        baseUrl = "https://{0}{1}distributions/{2}?surveyId={3}".format(
            self.dataCenter, self.qualtricsapi, distributionId, surveyId
        )

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200

        return response.json()["result"]

    def exportUploadedFiles(self, surveyId, DataExportTags, saveDir=None):
        """Download all user uploaded files associated with specific questions from one
        survey

        Args:
            surveyId (str):
                Unique id string of survey.  Get either from web interface or via
                getSurveyId
            DataExportTags (list):
                Data Export Tags for all questions with uploaded files
            saveDir (str, optional):
                Full path to save location.  If None (default) uses system tmp dir

        Returns:
            list:
                Full paths of downloaded files.
                The survey results will be a CSV file with a filename that is the same
                as the survey name, except with any colons replaced with underscores,
                located in the same directory as the downloaded files.
                The files will be named as: ResponseId-FileId-fileName where ResponseId
                and FileId match the entries in the survey results and fileName is the
                original fileName of the upload.

        Notes:
            https://api.qualtrics.com/1071635f5a615-retrieve-a-user-uploaded-file

        """

        # get survey name from ID
        if surveyId not in self.surveyIds:
            self.listSurveys()
            assert surveyId in self.surveyIds, f"Survey ID {surveyId} not found."

        surveyname = self.surveyNames[self.surveyIds == surveyId][0]

        # synthesize base URL
        baseUrl = (
            f"https://{self.dataCenter}{self.qualtricsapi}surveys/{surveyId}/responses/"
        )

        # export survey results and read output
        tmpdir = self.exportSurvey(surveyId, saveDir=saveDir)
        if ":" in surveyname:
            surveyname = surveyname.replace(":", "_")
        surveyfile = os.path.join(tmpdir, surveyname + ".csv")
        assert os.path.isfile(surveyfile), "Survey results not where expected."
        surveyres = pandas.read_csv(surveyfile, header=[0, 1, 2])

        # get all response IDs
        responseIds = surveyres["ResponseId"].values.flatten()

        # loop through each data export tag and download the associated file for each
        # response
        outnames = []
        for DataExportTag in DataExportTags:
            # get all ids and filenames for current tag
            fids = surveyres[f"{DataExportTag}_Id"].values.flatten()
            fnames = surveyres[f"{DataExportTag}_Name"].values.flatten()

            # loop through everything
            for rid, fid, fname in zip(responseIds, fids, fnames):
                durl = f"{baseUrl}{rid}/uploaded-files/{fid}"
                requestDownload = requests.request(
                    "GET", durl, headers=self.headers_post, stream=True
                )
                assert requestDownload.status_code == 200, (
                    f"Download failed for file {fid} on response {rid}."
                )

                outname = os.path.join(tmpdir, f"{rid}-{fid}-{fname}")
                with open(outname, "wb") as ff:
                    ff.write(requestDownload.content)
                outnames.append(outname)

        return outnames

    def exportSurvey(self, surveyId, fileFormat="csv", useLabels="true", saveDir=None):
        """Download and extract survey results

        Args:
            surveyId (str):
                Unique id string of survey.  Get either from web interface or via
                getSurveyId
            fileFormat (str):
                Format to download (must be csv, tsv, or spss)
            useLabels (str):
                Use choice labels ("true" or "false", defaults "true")
            saveDir (str, optional):
                Full path to save location.  If None (default) uses system tmp dir

        Returns:
            str:
                Full path to directory where unzipped file will be.  Filename
                should be the same as the survey name except with any colons replaced
                with underscores

        Notes:
            Adapted from
            https://api.qualtrics.com/docs/getting-survey-responses-via-the-new-export-apis


        """
        assert fileFormat in [
            "csv",
            "tsv",
            "spss",
        ], "fileFormat must be either csv, tsv, or spss"

        # Setting static parameters
        # requestCheckProgress = 0.0
        progressStatus = "inProgress"
        baseUrl = "https://{0}{2}surveys/{1}/export-responses/".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        # Step 1: Creating Data Export
        downloadRequestUrl = baseUrl
        downloadRequestPayload = '{{"useLabels":{0}, "format":"{1}"}}'.format(
            useLabels, fileFormat
        )
        downloadRequestResponse = requests.request(
            "POST",
            downloadRequestUrl,
            data=downloadRequestPayload,
            headers=self.headers_post,
        )
        if downloadRequestResponse.status_code == 500:
            downloadRequestResponse = requests.request(
                "POST",
                downloadRequestUrl,
                data=downloadRequestPayload,
                headers=self.headers_post,
            )

        progressId = downloadRequestResponse.json()["result"]["progressId"]
        # print(downloadRequestResponse.text)
        print("Qualtrics download started.")

        # Step 2: Checking on Data Export Progress and waiting until export is ready
        while progressStatus != "complete" and progressStatus != "failed":
            # print ("progressStatus=", progressStatus)
            requestCheckUrl = baseUrl + progressId
            requestCheckResponse = requests.request(
                "GET", requestCheckUrl, headers=self.headers_tokenOnly
            )
            # requestCheckProgress = \
            #    requestCheckResponse.json()["result"]["percentComplete"]
            # print("Download is " + str(requestCheckProgress) + " complete")
            progressStatus = requestCheckResponse.json()["result"]["status"]

        # step 2.1: Check for error
        if progressStatus == "failed":
            raise Exception("export failed")

        print("Download complete.")

        fileId = requestCheckResponse.json()["result"]["fileId"]

        # Step 3: Downloading file
        requestDownloadUrl = baseUrl + fileId + "/file"
        requestDownload = requests.request(
            "GET", requestDownloadUrl, headers=self.headers_post, stream=True
        )

        # Step 4: Unzipping the file
        if saveDir is None:
            saveDir = os.path.join(tempfile.gettempdir(), surveyId)
        zipfile.ZipFile(io.BytesIO(requestDownload.content)).extractall(saveDir)

        return saveDir

    def createSurvey(self, surveyname):
        """Create a new survey

        Args:
            surveyname (str):
                Name of survey

        Returns:
            str:
                Unique survey id

        Notes:
            Adapted from https://api.qualtrics.com/reference#create-survey
            English and ProjectCategory: CORE are hard-coded.  Qualtrics will allow you
            to create multiple surveys with the same name, but we would like to enforce
            uniqueness so this is explicitly dissallowed by the method.

        """

        res = self.getSurveyNames()

        assert surveyname not in res, "Survey with that name already exists."

        baseUrl = "https://{0}{1}survey-definitions".format(
            self.dataCenter, self.qualtricsapi
        )

        data = {"SurveyName": surveyname, "Language": "EN", "ProjectCategory": "CORE"}

        response = requests.post(baseUrl, json=data, headers=self.headers_post)

        try:
            assert response.status_code == 200
        except AssertionError:
            print("Survey create failed.")
            print(response.text)

        surveyId = response.json()["result"]["SurveyID"]

        return surveyId

    def shareSurvey(self, surveyId, sharewith):
        """Share survey with another qualtrics user
        Args:
            surveyId (str):
                Unique survey id string
            sharewith (str):
                Qualtrics id to share survey with
        Returns:
            None

        Notes:
        """

        baseUrl = "https://{0}{2}surveys/{1}/permissions/collaborations".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        data = {
            "userId": sharewith,
            "permissions": {
                "surveyDefinitionManipulation": {
                    "copySurveyQuestions": False,
                    "editSurveyFlow": False,
                    "useBlocks": False,
                    "useSkipLogic": False,
                    "useConjoint": False,
                    "useTriggers": False,
                    "useQuotas": False,
                    "setSurveyOptions": False,
                    "editQuestions": False,
                    "deleteSurveyQuestions": False,
                    "useTableOfContents": False,
                    "useAdvancedQuotas": False,
                },
                "surveyManagement": {
                    "editSurveys": False,
                    "activateSurveys": False,
                    "deactivateSurveys": False,
                    "copySurveys": False,
                    "distributeSurveys": False,
                    "deleteSurveys": False,
                    "translateSurveys": False,
                },
                "response": {
                    "editSurveyResponses": False,
                    "createResponseSets": False,
                    "viewResponseId": True,
                    "useCrossTabs": True,
                    "useScreenouts": True,
                },
                "result": {
                    "downloadSurveyResults": True,
                    "viewSurveyResults": True,
                    "filterSurveyResults": True,
                    "viewPersonalData": True,
                },
            },
        }

        tmp = requests.post(baseUrl, headers=self.headers_post, json=data)
        assert tmp.status_code == 200, "Could not share survey."

    def getSurvey(self, surveyId):
        """Get a Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId

        Returns:
            dict:
                Dictionary of survey (response.json()['result'])

        """

        baseUrl = "https://{0}{2}survey-definitions/{1}".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200, "Could not get surveyId: {}".format(
            surveyId
        )

        return response.json()["result"]

    def deleteSurvey(self, surveyId):
        """Delete a Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId

        Returns:
            None

        """

        baseUrl = "https://{0}{2}survey-definitions/{1}".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        response = requests.delete(baseUrl, headers=self.headers_tokenOnly)

        assert response.status_code == 200, "Could not delete surveyId: {}".format(
            surveyId
        )

    def publishSurvey(self, surveyId):
        """Publish a Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId

        Returns:
            None

        """

        s = self.getSurvey(surveyId)

        baseUrl = "https://{0}{2}survey-definitions/{1}/versions".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        data = {"Description": s["SurveyName"], "Published": True}

        response = requests.post(baseUrl, json=data, headers=self.headers_post)
        assert response.status_code == 200, "Could not publish."

    def activateSurvey(self, surveyId):
        """Activate a Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId

        Returns:
            None

        """
        baseUrl = "https://{0}{2}surveys/{1}".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        data = {
            "isActive": True,
        }

        response = requests.put(baseUrl, json=data, headers=self.headers_put)
        assert response.status_code == 200, "Could not activate."

    def deactivateSurvey(self, surveyId):
        """Deactivate a Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId

        Returns:
            None

        """
        baseUrl = "https://{0}{2}surveys/{1}".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        data = {
            "isActive": False,
        }

        response = requests.put(baseUrl, json=data, headers=self.headers_put)
        assert response.status_code == 200, "Could not activate."

    def makeSurveyPrivate(self, surveyId):
        """Make a Survey private

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId

        Returns:
            None

        """

        data = self.getSurveyOptions(surveyId)
        data["SurveyProtection"] = "ByInvitation"

        baseUrl = "https://{0}{2}survey-definitions/{1}/options".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        response = requests.put(baseUrl, json=data, headers=self.headers_post)
        assert response.status_code == 200, "Could not update options."

    def getSurveyOptions(self, surveyId):
        """Return survey options

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId

        Returns:
            dict:
                Survey options data

        """

        baseUrl = "https://{0}{2}survey-definitions/{1}/options".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )
        response = requests.get(baseUrl, headers=self.headers_tokenOnly)

        return response.json()["result"]

    def updateSurveyOptions(self, surveyId, data):
        """Update survey options

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId
            data (dict):
                Dictionary of options (as returned by getSurveyData)

        Returns:
            None

        """
        baseUrl = "https://{0}{2}survey-definitions/{1}/options".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        response = requests.put(baseUrl, json=data, headers=self.headers_post)
        assert response.status_code == 200, "Could not update options."

    def addSurveyQuestion(self, surveyId, questionDef):
        """Add question to existing Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId
            questionDef (dict):
                Full question definition dictionary

        Returns:
            str:
                Question ID

        """
        baseUrl = "https://{0}{2}survey-definitions/{1}/questions".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        response = requests.post(baseUrl, json=questionDef, headers=self.headers_post)
        assert response.status_code == 200, "Couldn't add question."

        return response.json()["result"]["QuestionID"]

    def updateSurveyQuestion(self, surveyId, qId, questionDef):
        """Add question to existing Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId
            qId (str):
                Question ID string as returned by addSurveyQuestion
            questionDef (dict):
                Full question definition dictionary

        Returns:
            None

        """
        baseUrl = "https://{0}{2}survey-definitions/{1}/questions/{3}".format(
            self.dataCenter, surveyId, self.qualtricsapi, qId
        )

        response = requests.put(baseUrl, json=questionDef, headers=self.headers_post)
        assert response.status_code == 200, "Couldn't update question."

    def addSurveyBlock(self, surveyId, blockDef):
        """Add block to existing Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId
            blockDef (dict):
                Full block definition dictionary

        Returns:
            str:
                Block ID

        ..notes::
            See https://api.qualtrics.com/2d5286cc34ed6-create-block

        """
        baseUrl = "https://{0}{2}survey-definitions/{1}/blocks".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        response = requests.post(baseUrl, json=blockDef, headers=self.headers_post)
        assert response.status_code == 200, "Couldn't add block."

        return response.json()["result"]["BlockID"]

    def updateSurveyBlock(self, surveyId, blockId, blockData):
        """Add block to existing Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId
            blockId (str):
                Block ID string
            blockData (dict):
                Full block definition dictionary

        Returns:
            dict:
                response json payload

        ..notes::
            See https://api.qualtrics.com/54c20622ffd25-update-block

        """
        baseUrl = "https://{0}{1}survey-definitions/{2}/blocks/{3}".format(
            self.dataCenter, self.qualtricsapi, surveyId, blockId
        )

        response = requests.put(baseUrl, json=blockData, headers=self.headers_put)
        assert response.status_code == 200, "Couldn't update block."

        return response.json()

    def updateSurveyFlow(self, surveyId, flowData):
        """Add block to existing Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId
            flowData (dict):
                Full flow definition dictionary. Must contain flow id, type, data, and
                properties

        Returns:
            dict:
                response json payload

        ..notes::
            See https://api.qualtrics.com/be14598374903-update-flow

        """
        baseUrl = "https://{0}{1}survey-definitions/{2}/flow".format(
            self.dataCenter, self.qualtricsapi, surveyId
        )

        response = requests.put(baseUrl, json=flowData, headers=self.headers_put)
        assert response.status_code == 200, "Couldn't update flow."

        return response.json()

    def getSurveyQuotas(self, surveyId):
        """Get all quotas for a survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId

        Returns:
            dict:
                Dictionary of quotas (response.json()['result'])

        """
        baseUrl = "https://{0}{2}survey-definitions/{1}/quotas".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200, (
            "Could not get quotas for surveyId: {}".format(surveyId)
        )

        return response.json()["result"]

    def getSurveyQuotaGroups(self, surveyId):
        """Get a Survey's quota groups

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId

        Returns:
            list:
                 Quota ids (response.json()['result']["elements"][0]["Quotas"])

        """
        baseUrl = "https://{0}{2}survey-definitions/{1}/quotagroups".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200, (
            "Could not get quotas for surveyId: {}".format(surveyId)
        )

        return response.json()["result"]["elements"][0]["Quotas"]

    def addSurveyQuotaGroup(self, surveyId, quotaGroupName):
        """Add quota group to existing Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId
            quotaGroupName (str):
                Name of the new quota group

        Returns:
            str:
                Quota Group ID

        """
        baseUrl = "https://{0}{2}survey-definitions/{1}/quotagroups".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        data = {"Name": quotaGroupName, "Public": False, "MultipleMatch": "PlaceInAll"}

        response = requests.post(baseUrl, json=data, headers=self.headers_post)
        assert response.status_code == 200, "Couldn't add quota group."

        return response.json()["result"]["QuotaGroupID"]

    def addSurveyQuota(self, surveyId, quotaDef):
        """Add quota to existing Survey

        Args:
            surveyId (str):
                Survey ID string as returned by getSurveyId
            quotaDef (dict):
                Full question definition dictionary

        Returns:
            str:
                Quota ID

        """
        baseUrl = "https://{0}{2}survey-definitions/{1}/quotas".format(
            self.dataCenter, surveyId, self.qualtricsapi
        )

        response = requests.post(baseUrl, json=quotaDef, headers=self.headers_post)
        assert response.status_code == 200, "Couldn't add quota."

        return response.json()["result"]["QuotaID"]

    def listLibraries(self):
        """List all libraries

        Args:
            None

        Returns:
            dict:
                Dictionary of survey (response.json()['result'])

        """

        baseUrl = "https://{0}{1}libraries".format(self.dataCenter, self.qualtricsapi)

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200, "Could not get libraries."

        return response.json()["result"]

    def listLibraryMessages(self, libraryId):
        """list messages in a library

        Args:
            libraryId (str):
                Library ID string

        Returns:
            list:
                message dictionaries

        """
        baseUrl = "https://{0}{2}libraries/{1}/messages".format(
            self.dataCenter, libraryId, self.qualtricsapi
        )

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200, "Couldn't get messages"

        return response.json()["result"]["elements"]

    def getLibraryMessage(self, libraryId, messageId):
        """get message from a library

        Args:
            libraryId (str):
                Library ID string
            messageId (str):
                Message ID string

        Returns:
            dict:
                message contents

        """
        baseUrl = "https://{0}{2}libraries/{1}/messages/{3}".format(
            self.dataCenter, libraryId, self.qualtricsapi, messageId
        )

        response = requests.get(baseUrl, headers=self.headers_tokenOnly)
        assert response.status_code == 200, "Couldn't get messages"

        return response.json()["result"]

    def createLibraryMessage(self, libraryId, subject, msg, category="thankYou"):
        """Create message in a library

        Args:
            libraryId (str):
                Library ID string
            subject (str):
                Message description
            msg (str):
                Message text
            category (str):
                Message category: invite, inactiveSurvey, reminder, thankYou,
                endOfSurvey, general, validation, lookAndFeel, emailSubject, smsInvite

        Returns:
            str:
                message id

        """
        baseUrl = "https://{0}{2}libraries/{1}/messages".format(
            self.dataCenter, libraryId, self.qualtricsapi
        )

        data = {
            "description": subject,
            "category": category,
            "messages": {"en": msg},
        }

        response = requests.post(baseUrl, json=data, headers=self.headers_post)
        assert response.status_code == 200, "Couldn't create message."

        return response.json()["result"]["id"]

    def getLibraryId(self, libraryName=None):
        """Find qualtrics library id by name

        Args:
            libraryName (str, optional):
                Library name. If None (default), return the user's personal
                library ID (``self.libraryId``).

        Returns:
            str:
                Library ID


        """
        if libraryName is None:
            return self.libraryId

        # get libraryId
        libs = self.listLibraries()["elements"]
        for lib in libs:
            if lib["libraryName"] == libraryName:
                break
        assert lib["libraryName"] == libraryName, "Library {} not found.".format(
            libraryName
        )
        libraryId = lib["libraryId"]

        return libraryId

    def gen_thankyou(self, msgdesc, libraryId):
        """ "Create thank you message or return id of existing message

        Args:
            msgdesc (str):
                Message description.  Should be unique.
            libraryId (str):
                Library ID

        Returns:
            str:
                Message ID

        """

        thanksmsgid = None
        thanksmsgdesc = f"{msgdesc} Completed"
        for m in self.listLibraryMessages(libraryId):
            if m["description"] == thanksmsgdesc:
                thanksmsgid = m["id"]
                break

        if thanksmsgid is None:
            print(f"Thank you message {msgdesc} not found. Creating new message")

            thanksmsg = (
                f"""Thank you for completing the {msgdesc}"""
                """.&nbsp; Your responses have been recorded.&nbsp; If you need to """
                """make any changes to your responses, please email """
                """maegrad@cornell.edu."""
            )
            thanksmsgid = self.createLibraryMessage(
                libraryId,
                thanksmsgdesc,
                thanksmsg,
                category="thankYou",
            )

        return thanksmsgid

    def gen_reminder(self, msgdesc, libraryId, duedate=None):
        """Create reminder message or return id of existing message

        Args:
            msgdesc (str):
                Message description.  Should be unique.
            libraryId (str):
                Library ID
            duedate (str, optional):
                String describing the due date. If None (default), the reminder
                omits the due-date sentence.

        Returns:
            str:
                Message ID

        Notes:
            If a library message with description ``"{msgdesc} Reminder"`` already
            exists, its ID is returned as-is, regardless of ``duedate``.

        """

        remindmsgid = None
        remindmsgdesc = f"{msgdesc} Reminder"
        for m in self.listLibraryMessages(libraryId):
            if m["description"] == remindmsgdesc:
                remindmsgid = m["id"]
                break

        if remindmsgid is None:
            print(f"Reminder message for {msgdesc} not found. Creating new message")

            linkmsg = (
                r"""<strong>Follow this link to the Survey: </strong>"""
                r"""<br />${l://SurveyLink?d=Take the Survey}</p><p>Or copy and """
                r"""paste the URL below into your internet browser:<br />"""
                r"""${l://SurveyURL}</p><p>&nbsp;</p>"""
            )
            if duedate is None:
                remindmsg = "<p>" + linkmsg
            else:
                remindmsg = (
                    rf"""<p>Please complete your {msgdesc} by {duedate}."""
                    r"""<br /><br />""" + linkmsg
                )

            remindmsgid = self.createLibraryMessage(
                libraryId,
                remindmsgdesc,
                remindmsg,
                category="reminder",
            )

        return remindmsgid

    def gen_reminders(
        self,
        reminderdates,
        distributionId,
        libraryId,
        remindmsgid,
        subject,
        replyTo="no-reply@cornell.edu",
        fromName="A Survey Robot",
        timezone="US/Eastern",
    ):
        """Schedule reminder distributions for an existing survey distribution

        Args:
            reminderdates (list):
                Reminder send times as strings in format "YYYY-MM-DD HH:MM:SS",
                in the local time zone given by ``timezone``.
            distributionId (str):
                ID of the parent distribution to send reminders for.
            libraryId (str):
                ID of the library containing the reminder message.
            remindmsgid (str):
                ID of the reminder library message (e.g., from
                :py:meth:`gen_reminder`).
            subject (str):
                Base email subject. Each reminder gets " Reminder N" appended.
            replyTo (str):
                Reply-to email address. Defaults to no-reply@cornell.edu.
            fromName (str):
                Sender display name. Defaults to "A Survey Robot".
            timezone (str):
                pytz time zone name of ``reminderdates``. Defaults to US/Eastern.

        Returns:
            None

        """

        # loop through all reminder dates and generate reminders
        for jj, date in enumerate(reminderdates):
            # figure out correct UTC tiem to send
            local = pytz.timezone(timezone)
            naive = datetime.strptime(date, "%Y-%m-%d %H:%M:%S")
            local_dt = local.localize(naive, is_dst=None)
            sendDate = local_dt.astimezone(pytz.utc)

            _ = self.createReminderDistribution(
                distributionId,
                libraryId,
                remindmsgid,
                f"{subject} Reminder {jj + 1}",
                sendDate,
                replyTo=replyTo,
                fromName=fromName,
            )
