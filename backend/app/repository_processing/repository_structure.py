class RepositoryStructureExtractor:

    def extract(self, processed_files):

        languages = set()
        files_by_language = {}

        for file_data in processed_files:

            language = file_data["language"]

            languages.add(language)

            if language not in files_by_language:
                files_by_language[language] = []

            files_by_language[language].append(
                file_data["metadata"].relative_path
            )

        return {
            "total_files": len(processed_files),
            "languages": sorted(languages),
            "files_by_language": files_by_language
        }