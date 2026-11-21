<?php
include_once("conexao.php");
$nome = mysqli_escape_string($conexao, $_POST['nome']);
$endereco = $_POST['endereco'];
$telefone = $_POST['telefone'];
$email = $_POST['email'];

$sql= "INSERT INTO cliente (id, nome, endereco, telefone, email) VALUES (NULL, '$nome', '$endereco', '$telefone', '$email')";
mysqli_query($conexao,$sql);
mysqli_close($conexao);

// Exibe os dados recebidos
echo "Cliente recebido com sucesso!<br>";

?>