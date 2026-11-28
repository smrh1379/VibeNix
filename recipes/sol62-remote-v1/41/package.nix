{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "developer-disk-image";
  version = "0.2.0";
  pyproject = true;

  src = python3Packages.fetchPypi {
    pname = "developer_disk_image";
    inherit version;
    hash = "sha256-21aLIuwznYtWsprptCAjDq4yL+ab50zZn9Dv+w7y4o8=";
  };

  build-system = with python3Packages; [
    setuptools
    setuptools-scm
    wheel
  ];

  dependencies = with python3Packages; [
    requests
  ];

  # The upstream tests contact GitHub.
  doCheck = false;
  pythonImportsCheck = [ "developer_disk_image.repo" ];
}
