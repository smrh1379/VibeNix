{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonPackage rec {
  pname = "progettihwsw";
  version = "0.1.3";

  src = fetchFromGitHub {
    owner = "ardaseremet";
    repo = "progettihwsw";
    tag = version;
    hash = "sha256-9dpZyQ7i3WNdDVyEBLz4bJcWF1Ap7SH089PXWYI6UOA=";
  };

  pyproject = true;

  build-system = with python3Packages; [ setuptools ];

  dependencies = with python3Packages; [
    aiohttp
    async-timeout
    lxml
  ];

  pythonImportsCheck = [ "ProgettiHWSW.ProgettiHWSWAPI" ];
}
