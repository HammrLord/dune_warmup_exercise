from storage_strategies.single_file import SingleFileStrategy
from storage_strategies.chunked_files import ChunkedFilesStrategy
from storage_strategies.individual_files import IndividualFilesStrategy

STRATEGIES = {
    "single": SingleFileStrategy,
    "chunked": ChunkedFilesStrategy,
    "individual": IndividualFilesStrategy,
}
