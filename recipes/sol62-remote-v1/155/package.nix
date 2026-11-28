{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonPackage rec {
  pname = "price-parser";
  version = "0.4.0";

  src = fetchFromGitHub {
    owner = "scrapinghub";
    repo = "price-parser";
    tag = version;
    hash = "sha256-9f/+Yw94SVvg9fl9zYR9YEMwAgKHwySG5cysPMomnA0=";
  };

  pyproject = true;
  build-system = [ python3Packages.setuptools ];
  dependencies = [ python3Packages.attrs ];

  pythonImportsCheck = [ "price_parser" ];
}
