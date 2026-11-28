{
  lib,
  python3Packages,
  fetchFromGitHub,
  chromaprint,
}:

python3Packages.buildPythonApplication rec {
  pname = "audiomatch";
  version = "0.2.2";
  pyproject = true;

  src = fetchFromGitHub {
    owner = "unmade";
    repo = "audiomatch";
    tag = version;
    hash = "sha256-I7gTP2lwg4EDNmI+tVmI721/nEDShb7q21tD9tRbskY=";
  };

  env.AUDIOMATCH_NO_EXTENSIONS = "1";

  postPatch = ''
    substituteInPlace pyproject.toml \
      --replace-fail '"poetry>=0.12,<1.0"' '"poetry-core", "setuptools"' \
      --replace-fail 'poetry.masonry.api' 'poetry.core.masonry.api' \
      --replace-fail 'build = "build.py"' 'build = { script = "build.py", generate-setup-file = true }'
    substituteInPlace build.py \
      --replace-fail 'from distutils.extension import Extension' 'from setuptools import Extension'
  '';

  build-system = with python3Packages; [
    poetry-core
    setuptools
  ];

  makeWrapperArgs = [
    "--prefix PATH : ${lib.makeBinPath [ chromaprint ]}"
  ];

  pythonImportsCheck = [ "audiomatch" ];
}
