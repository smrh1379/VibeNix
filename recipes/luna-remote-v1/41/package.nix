{
  lib,
  python3Packages,
  fetchFromGitHub,
  fetchPypi,
}:

python3Packages.buildPythonApplication rec {
  pname = "developer-disk-image";
  version = "0.2.0";

  src = fetchPypi {
    pname = "developer_disk_image";
    inherit version;
    hash = "sha256-21aLIuwznYtWsprptCAjDq4yL+ab50zZn9Dv+w7y4o8=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    setuptools
    setuptools-scm
    wheel
  ];

  dependencies = with python3Packages; [
    requests
  ];

  pythonImportsCheck = [
    "developer_disk_image"
  ];
}
