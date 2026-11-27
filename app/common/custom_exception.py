import sys

class CustomException(Exception):
    def __init__(self,message:str,get_detailed:Exception=None):
        self.error_message = self.get_detailed_error(message, get_detailed)
        super().__init__(self.error_message)

    @staticmethod
    def get_detailed_error(message, get_detailed):
        _, _, tb = sys.exc_info()
        file_name = tb.tb_frame.f_code.co_filename if tb else "unknown file"
        line_no = tb.tb_lineno if tb else "unknown line_no" 

        return(
            f"{message} | {get_detailed}"
            f"File: {file_name} | Line: {line_no}"
        )
    def __str__(self):
        return self.error_message