class PipelineError(Exception):
    pass


class ExtracaoError(PipelineError):
    pass


class TransformacaoError(PipelineError):
    pass


class CargaError(PipelineError):
    pass
